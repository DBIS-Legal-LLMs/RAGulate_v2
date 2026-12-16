# Take over RAGulate

What the person who runs RAGulate needs to own: **access and secrets**. How to do things is in the other pages ([README.md](README.md)). RAGulate shares the server, Traefik and auth-service with GRIPL; GRIPL-v2's `docs/handover.md` covers those parts.

## Access

| What | Why you need it | Check |
|---|---|---|
| GitHub organisation `DBIS-Legal-LLMs`, admin on `RAGulate_v2` (and `auth-service`, `GRIPL-v2`) | merge pull requests, run workflows, create releases, set the repository variable | open *Settings* of the repository |
| Package access to `ragulate-backend`, `ragulate-rag`, `ragulate-frontend` on ghcr.io | CI publishes them, the server pulls them | GitHub -> organisation -> *Packages* |
| SSH account on the server in the groups `docker` and `project-gripl` | everything in [server-operations.md](server-operations.md) | `ssh <user>@<server>`, then `id` |
| VPN or university network | the server accepts only these (`ALLOWED_CIDRS`) | open the site |
| An account at OpenRouter that owns the RAGulate key | see below | OpenRouter dashboard |

Remove the access of people who leave: server user, GitHub organisation, the token that is logged in to ghcr.io on the server.

## Secrets and where they live

| What | Where |
|---|---|
| `MONGO_ROOT_PASSWORD`, `NEO4J_PASSWORD`, `OPENROUTER_API_KEY` | `/srv/gripl/prod/ragulate/.env` |
| `LLM_API_KEY`, `EMBEDDING_API_KEY` | `/srv/gripl/prod/ragulate/rag.env` |
| The GitHub token used for `docker login ghcr.io` | `~/.docker/config.json` of the account that runs the stacks (the same login as GRIPL; it needs `read:packages` on the `ragulate-*` packages) |
| The repository variable `RAGULATE_PUBLIC_URL` | GitHub: *Settings -> Secrets and variables -> Actions -> Variables* (not a secret, but the frontend image depends on it) |

Not in Git, not in the images. Keep a copy of both env files where the successor can reach them and nobody else can, and update it when a value changes. The passwords must match the volumes ([troubleshooting.md](troubleshooting.md)).

## The OpenRouter key

RAGulate uses a **separate OpenRouter key** (not GRIPL's), so that its cost is visible and the key can be revoked alone. It is used by the backend (`OPENROUTER_API_KEY`) and by ragulate-rag (`LLM_API_KEY`, `EMBEDDING_API_KEY`; the same key can serve all three). It must have a **credit limit** set at OpenRouter: every user of the site spends from it, and ingesting the corpus costs real credit. When the credit runs out chat answers fail; replace or top up the key and run `docker compose up -d` after changing the files. Per-user keys are planned (issue #113).

## Accounts

Accounts and roles are kept by auth-service, not by RAGulate. Creating a superuser, changing roles and resetting a key are in GRIPL-v2's `docs/users-and-roles.md` and the auth-service README. RAGulate has no roles of its own today: every signed-in user can use every feature, and what a user sees is limited to their own chats and folders (`user_id`).

## What is not automated

* **Backups:** the updater does not yet back up this stack's MongoDB and Neo4j volumes; until it does, back up by hand ([server-backup.md](server-backup.md)) and copy backups off the server.
* **Update timer:** it has to be enabled once per stack ([server-install.md](server-install.md#update)).
* **Corpus:** ingestion is manual, takes hours and costs credit; there is no way to update a single document (issue #147).
* **Access control:** only `ALLOWED_CIDRS`, no per-user limits.
* **Tests:** none; CI builds the images only.
* **Error log file:** not written yet (issue #167). The backend image is large (issue #166).
* **Certificate:** renewed by hand in the shared Traefik stack (dates in GRIPL's documentation).
* **Registration route:** needs `AUTH_EXPOSE=true` in the prod auth stack.

## Check that the handover worked

The successor should be able to do each of these alone, with the page named:

1. Run RAGulate locally and ask a question with retrieval ([local-development.md](local-development.md)).
2. Release a change and put it on prod ([develop-and-release.md](develop-and-release.md)).
3. Roll prod back ([server-operations.md](server-operations.md#roll-back)).
4. Back up and restore Mongo and the knowledge graph ([server-backup.md](server-backup.md)); practise the restore somewhere that is not prod.
5. Rotate the OpenRouter key and explain where it is used.
6. Find the cause of a symptom ([troubleshooting.md](troubleshooting.md)).
