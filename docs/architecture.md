# Architecture

What the parts of RAGulate are, how a question travels through them, and where each part runs locally and on the server.

## Services

| Service | What it does | Code | Local port | Server |
|---|---|---|---|---|
| Frontend | Next.js chat UI. Its own server handles login, token refresh and logout (`/api/session/*`) | `Frontend/` | 3000 (`pnpm dev`, not in Docker) | `ragulate-frontend`, port 3000 inside the network |
| Backend | FastAPI: chats, folders, streaming answers, verifies JWTs, calls the LLM | `Backend/api_v2/app/` | 8000 (`ragulate_backend_v2`) | `ragulate-backend`, port 8000 |
| ragulate-rag | FastAPI + LightRAG: knowledge-graph retrieval over the GDPR corpus. Has no login | `Backend/ragulate-rag/app/` | 8181 (container 8081) | `ragulate-rag`, port 8081, no public route |
| Neo4j | graph store of ragulate-rag, RAGulate's own instance | image `neo4j` | 7475 (browser), 7688 (bolt) | `ragulate-neo4j`, no public route |
| MongoDB | `folders`, `chat_sessions`, `chat_messages` | image `mongo` | 27017 | `ragulate-mongo`, no public route |
| auth-service | accounts, login, JWT issuance; own repository, shared with GRIPL | [auth-service](https://github.com/DBIS-Legal-LLMs/auth-service) | 8100 | `auth-service` on the network `dbis-prod` |
| Traefik | HTTPS, host routing, IP allow-list, rate limits (server only) | GRIPL-v2 `deploy/traefik` | | one for all stacks |

Local services come from `Backend/docker-compose.yml`; the server stack is `deploy/ragulate/docker-compose.yml` (project `ragulate-prod`, folder `/srv/gripl/prod/ragulate`).

## Chat: from question to answer

```
browser --(Bearer access token, SSE)--> backend  POST /api/chat/{id}/messages
   backend: verify JWT (JWKS of auth-service) -> store the user message in MongoDB
   backend: load the whole chat history from MongoDB
   backend -> ragulate-rag  POST /api/query {query: latest message, mode: hybrid}   (optional)
        ragulate-rag: LightRAG retrieval over Neo4j + vectors in rag_working_dir
   backend: retrieved passages become a system message; history follows
   backend -> OpenRouter (streaming chat completion, model OPENROUTER_MODEL)
   backend --> browser: SSE events  chunk ... done | error
   backend: store the assistant message, update the chat's updated_at
```

* **Retrieval is single-turn:** only the latest user message is the query; the whole history goes to the answering LLM call (`services/rag_service.py`).
* **RAG is optional:** if `RAGULATE_RAG_URL` is unset, `ragulate-rag` is unreachable or answers an error, the backend logs `ragulate-rag query failed, falling back to plain chat` and answers without context.
* **SSE events** (`services/chat_service.py`): `{"type":"chunk","content":...}` per piece, `{"type":"done","content":<full answer>,"user_message_id":...,"assistant_message_id":...}` at the end, `{"type":"error","content":...}` on failure. The LLM call runs in a shielded task, so closing the browser does not lose the answer; it is stored anyway.
* **LLM key:** today the backend uses the server-wide `OPENROUTER_API_KEY` and one model (`OPENROUTER_MODEL`); per-user keys are issue #113.

## Authentication

Accounts live in auth-service. The backend never sees a password: it fetches auth-service's public keys from `{AUTH_SERVICE_URL}/.well-known/jwks.json` (cached 5 minutes) and accepts any validly signed, unexpired access token; the user id is the token's `sub` and keys every document (`user_id` / `owner_id`) (`core/jwt_verification.py`, `core/deps.py`).

* **Login, refresh, logout** are done by the frontend's own server (`Frontend/app/api/session/{login,refresh,logout}`), which calls `AUTH_SERVICE_URL` (runtime variable). The short-lived access token is kept in `localStorage` and sent as a bearer token; the refresh token lives in the `ragulate_refresh` cookie (`HttpOnly`, `SameSite=Lax`, `Secure` over https, 30 days).
* **Registration** is called by the **browser** directly on `NEXT_PUBLIC_AUTH_SERVICE_URL` (compiled in at build time). On the server this address is the public site itself and Traefik routes `/auth/register*` to auth-service.
* An access token stays valid for its lifetime (auth-service default 15 minutes) even if the account is deleted meanwhile; the backend does no lookup.
* The backend reads a per-app role claim but enforces no roles today.

Implemented in: `Frontend/app/auth-context.tsx`, `Frontend/lib/authenticated-fetch.ts`, `Frontend/lib/client-session.ts`, `Frontend/lib/session.ts`, `Frontend/app/api/session/*/route.ts` (frontend); `Backend/api_v2/app/core/` (backend).

The browser calls the backend **directly** (`NEXT_PUBLIC_API_BACKEND`, compiled in at build time); there is no proxy in the frontend (issue #156). On the server Traefik therefore routes only these backend paths on the public host: `/api/chat`, `/api/folders`, `/api/models`, `/api/health`. The backend's API docs are not routed.

## Data

MongoDB database `MONGO_DB_NAME` (`ragulate_db`):

| Collection | Fields |
|---|---|
| `folders` | `title`, `owner_id`, `parent_id`, `created_at` |
| `chat_sessions` | `user_id`, `title`, `folder_id`, `created_at`, `updated_at` |
| `chat_messages` | `chat_id`, `user_id`, `role` (`user`/`assistant`), `content`, `created_at` |

Indexes are created when the backend starts (`main.py`). More detail: `Common/Backend/Architecture/`.

## Volumes

| Volume (local / server `ragulate-prod_...`) | Holds | Lost means |
|---|---|---|
| `mongo_data` / `mongo-data` | MongoDB | chats and folders |
| `ragulate_neo4j_data` / `neo4j-data` | the knowledge graph | re-ingest (hours, costs LLM credit) |
| `ragulate_rag_working_dir` / `rag-working-dir` | LightRAG vector and key-value files; belongs together with the Neo4j volume | same |
| `hf_cache` / `huggingface-cache` | downloaded model files | re-download |

On the server the source documents (PDFs, extracted text) are read from the git checkout (`repo/Backend/ragulate-rag/data`, mounted read-only); locally from `Backend/ragulate-rag/data`.

## Where things are decided

| Setting | Local | Server |
|---|---|---|
| Backend settings | `Backend/.env` | `.env` of the stack (compose passes them) |
| ragulate-rag settings (LLM, embedding model and dimension, Neo4j) | `Backend/ragulate-rag/.env` | `rag.env` of the stack |
| Frontend addresses | `Frontend/.env.local` | compiled into the image by CI (`RAGULATE_PUBLIC_URL`), plus `AUTH_SERVICE_URL` at runtime |

The embedding model and its dimension are fixed by the data: a knowledge graph ingested with one model cannot be queried with another.
