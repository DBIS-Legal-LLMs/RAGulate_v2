# RAGulate_v2 - LegalQA Chatbot

A Masters project implementing a Legal Question-Answering chatbot using
Retrieval-Augmented Generation (RAG): a session-based chat UI backed by a
FastAPI service, OpenRouter for LLM inference, and MongoDB for storage.

<p align="left">
<img src="https://skillicons.dev/icons?i=next,react,tailwind,ts,mongodb,fastapi,docker"/>
</p>

**[Features](#features) · [Quick start](#quick-start) · [Configuration](#configuration) · [Project structure](#project-structure) · [Documentation](#documentation) · [Releases](#releases-and-versioning) · [TODOs](#todos)**

---

## Features

- **Authentication** — delegated to `auth-service`; this backend only verifies tokens. Role-based access control is *planned*, not yet enforced.
- **Session & folder management** — create, rename, and delete chats and folders; a chat can live in a folder or stand alone.
- **Streaming chat** — token-by-token responses; full conversation history goes to the LLM for context.
- **LLM provider** — OpenRouter (cloud), model/provider configurable via env vars and user settings.
- **RAG pipeline** — `ragulate-rag` (`Backend/ragulate-rag/`, own FastAPI + LightRAG + Neo4j instance, seeded with GDPR regulation + EDPB guidance) supplies retrieved context. Retrieval is single-turn (latest message only); optional — chat still works as plain LLM output if it's unset or unreachable.
- **Persistent storage** — MongoDB collections `folders`, `chat_sessions`, `chat_messages`, all keyed by the `user_id` `auth-service` issues (no local `users` collection anymore).
- **Planned:** shared chat rooms with the assistant as a participant, a January 2027 follow-up (not implemented; no issues yet).

## Quick start

Prerequisites: Docker with Compose, Node.js >= 20.10 with pnpm, an [OpenRouter API key](https://openrouter.ai/), and a running [`auth-service`](https://github.com/DBIS-Legal-LLMs/auth-service) (default `http://localhost:8100`).

```bash
cp .env.example Backend/.env
cp Backend/ragulate-rag/.env.example Backend/ragulate-rag/.env
cp Frontend/.env.example Frontend/.env.local        # fill in the three files, see Configuration

cd Backend && docker compose up -d --build           # mongodb, backend :8000, ragulate-rag :8181, neo4j :7475
cd ../Frontend && pnpm install && pnpm dev           # http://localhost:3000
```

Health check: `curl http://localhost:8000/api/health` (backend docs: `http://localhost:8000/docs`). The knowledge graph is empty until the corpus is ingested (hours, costs LLM credit); chat works without it. Ingestion, logs, resetting and the Mongo/Neo4j commands: [docs/local-development.md](docs/local-development.md).

## Configuration

`Backend/.env`:

| Variable | Description |
|---|---|
| `APP_ENV` | `local` (host machine) or `docker` (container) |
| `MONGO_URL` | MongoDB connection string (default: `mongodb://mongodb:27017`) |
| `MONGO_DB_NAME` | Name of the database |
| `AUTH_SERVICE_URL` | Base URL of `auth-service` — JWKS fetched from `{AUTH_SERVICE_URL}/.well-known/jwks.json`. Running locally: `http://localhost:8100`. This backend in Docker, `auth-service` also in Docker on the same host: `http://host.docker.internal:8100`. |
| `CORS_ALLOWED_ORIGINS` | Browser origins allowed to call this API. Default (`http://localhost:3000`) matches the frontend's default port — wrong value shows up as a CORS error on login, not a backend error. |
| `OPENROUTER_API_KEY` / `OPENROUTER_BASE_URL` / `OPENROUTER_MODEL` / `OPENROUTER_EMBEDDINGS_MODEL` | OpenRouter credentials + model choice |
| `RAGULATE_RAG_URL` | Base URL of `ragulate-rag`. Optional — chat works without it, just without retrieval |
| `RAGULATE_RAG_TIMEOUT` | Seconds to wait for a `ragulate-rag` response before falling back to plain chat (default `180` — real hybrid-mode queries against a populated corpus legitimately take 60–120s+) |

And in `Frontend/.env.local` (copy from `Frontend/.env.example`):

| Variable | Description |
|---|---|
| `NEXT_PUBLIC_AUTH_SERVICE_URL` | Where the browser calls `auth-service` directly for registration (default `http://localhost:8100`; compiled in at build time) |
| `AUTH_SERVICE_URL` (frontend) | Where the frontend's own server calls `auth-service` for login, refresh and logout; read at runtime, defaults to `NEXT_PUBLIC_AUTH_SERVICE_URL` |
| `NEXT_PUBLIC_API_BACKEND` | This backend's own URL (default `http://localhost:8000`) |

`Backend/ragulate-rag/.env` holds the RAG service's own LLM and embedding keys and its Neo4j settings (commented in `Backend/ragulate-rag/.env.example`).

## Project structure

```
RAGulate_v2/
├── Backend/
│   ├── api_v2/app/          # FastAPI application (routes, core = JWT verification, db, models, services)
│   ├── ragulate-rag/        # RAGulate's own RAG service (FastAPI + LightRAG + Neo4j)
│   │   ├── data/            # GDPR PDFs + extracted text (starting corpus)
│   │   └── scripts/         # extract_pdfs.py, ingest.py (offline, no ingestion API)
│   ├── Dockerfile, docker-compose.yml (local), requirements.txt
├── Frontend/                # Next.js application
├── deploy/ragulate/         # server stack: compose, env examples
├── docs/                    # documentation
├── Common/                  # older setup guides, architecture notes, meeting notes
└── .env.example
```

## Documentation

The pages are listed in [docs/README.md](docs/README.md): [architecture](docs/architecture.md) (services, data flow, authentication and sessions), [local development](docs/local-development.md), [develop and release](docs/develop-and-release.md), the server pages ([install](docs/server-install.md), [operations](docs/server-operations.md), [backup](docs/server-backup.md), [corpus restore](docs/corpus-restore.md)), [troubleshooting](docs/troubleshooting.md) and [handover](docs/handover.md). The step-by-step setup guides are in [`Common/Backend/Setup/`](Common/Backend/Setup/).

## Releases and versioning

Versions are computed by CI from [Conventional Commits](https://www.conventionalcommits.org); nothing is versioned by hand. Feature PRs go into `dev` with **Squash and merge** (the PR title must be a conventional commit); `dev` goes into `main` with **Create a merge commit**, which promotes the newest release to `:prod`. The server runs only prod (no dev stack, no `:dev` tag). Details, the prefix table and the exact promotion commands: [docs/develop-and-release.md](docs/develop-and-release.md).

Implemented in: `.github/workflows/ci.yml`, `promote.yml`, `pr-title.yml`, `.github/scripts/next-version.sh`. The images are built from `Backend/Dockerfile`, `Backend/ragulate-rag/Dockerfile` and `Frontend/Dockerfile`; the frontend image bakes in `NEXT_PUBLIC_AUTH_SERVICE_URL` and `NEXT_PUBLIC_API_BACKEND` at build time (CI passes the repository variable `RAGULATE_PUBLIC_URL`). There are no automated tests yet, so a pull request is checked by building the images. Running on the server: [docs/server-install.md](docs/server-install.md).

## TODOs
- Add reranking for better retrieval quality (`ragulate-rag` supports it, off by default)
- Show sources/citations for retrieved context in the chat UI (`ragulate-rag`'s responses already carry per-chunk source attribution — this is a frontend task)
- Implement graceful backend shutdown
- Allow custom session names
- Improve markdown rendering in the chat UI (lists, code blocks)
- Extract `ragulate-rag`'s pipeline into a standalone template repo, generalized beyond GDPR, once another project wants its own instance
