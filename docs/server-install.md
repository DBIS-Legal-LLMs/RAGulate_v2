# Server deployment

RAGulate runs on the project server (the same one as GRIPL and auth-service) as a **prod-only stack**: there is no dev stack, testing happens
locally. It reuses the server's shared parts: Traefik (HTTPS, host routing, protections), the Docker network `dbis-prod`, the
auth-service of prod, and the updater scripts that live in GRIPL-v2's `deploy/scripts` (`/srv/gripl/bin`). The structure is the one of GRIPL;
GRIPL's `deploy/README.md` and `docs/server-operations.md` explain the shared parts.

| What | Value |
|---|---|
| Stack folder | `/srv/gripl/prod/ragulate` (`compose.yaml` → `repo/deploy/ragulate/docker-compose.yml`, `.env`, `rag.env`, `logs/`, `repo/`) |
| Compose project | `ragulate-prod` (volumes `ragulate-prod_neo4j-data`, `_rag-working-dir`, `_mongo-data`, `_huggingface-cache`) |
| Address | `https://ragulate.<base>` (today `ragulate.134.60.71.165.nip.io`), one label in front of the base domain, so the existing certificate covers it |
| Services | `ragulate-frontend`, `ragulate-backend`, `ragulate-rag`, `ragulate-neo4j`, `ragulate-mongo` |
| Images | `ghcr.io/dbis-legal-llms/ragulate-{backend,rag,frontend}:prod`, private like GRIPL's |
| Branch followed | `main` |

Only the frontend, a few backend paths (`/api/chat`, `/api/folders`, `/api/models`, `/api/health`) and the registration call of auth-service
(`/auth/register*`) are routed publicly, and only for the networks in `ALLOWED_CIDRS`. `ragulate-rag`, MongoDB and Neo4j have no public route
and no published port. Login is slowed down per client IP by Traefik.

Implemented in: `deploy/ragulate/docker-compose.yml`, `env.example`, `rag.env.example`.

## HTTPS certificate

Traefik serves a certificate from the server's private CA, which is limited to the base domain and the server's IP. `ragulate.<base>` is covered by
its wildcard (`*.<base>`), so RAGulate needs no certificate work of its own. Users must trust the **current** CA (`ca.crt`); the CA of the
old address is not valid for the new one. The certificate script (`make-selfsigned-cert.sh`) has to be run from a current clone: the checkout
`/srv/gripl/traefik/repo` follows `main` and does not update itself, so update it first (see GRIPL's `docs/server-operations.md`, "Update the updater itself").

## Access

`ALLOWED_CIDRS` in `.env` lists the networks that may reach the site (Traefik `ipallowlist`, comma separated). It is the university network
(`134.60.0.0/16`, confirm the ranges with the server admin) until RAGulate has per-user API keys; anyone inside can still register and use the
project's OpenRouter budget, so do not widen it before that. After editing `.env` run `docker compose up -d` in the stack folder.

## Memory

The server has 11 GiB of RAM, shared with GRIPL prod and dev. The limits below add up to about 4 GB, the budget for RAGulate:

| Container | Limit (`MEM_*` in `.env`) | Notes |
|---|---|---|
| `ragulate-frontend` | 320m | |
| `ragulate-backend` | 640m | |
| `ragulate-rag` | 1536m | reranking is off (`RERANK_BINDING=none`); the local reranker alone needs about 2 GB |
| `ragulate-neo4j` | 1g | heap 384m + page cache 256m |
| `ragulate-mongo` | 512m | WiredTiger cache 0.25 GB |

These are estimates, not measurements. Watch `docker stats --no-stream` after the first days and a restart count (`docker compose ps`)
that grows; a container killed for memory shows `OOMKilled` in `docker inspect`. Raise one limit in `.env` only after checking `free -h`.

## Secrets and keys

`.env` and `rag.env` are created from the examples by `init-stack.sh` and are never committed. Generate passwords with
`openssl rand -base64 24 | tr -d '/+='`.

* **OpenRouter:** RAGulate uses an OpenRouter key of its own (`OPENROUTER_API_KEY` in `.env`, `LLM_API_KEY` and `EMBEDDING_API_KEY` in
  `rag.env`; one key can be used for all three), not GRIPL's, so that the cost of each application is visible and each key can be
  revoked alone. Put a credit limit on it at OpenRouter.
* **Passwords:** `MONGO_ROOT_PASSWORD`, `NEO4J_PASSWORD`. Keep a copy of both files outside the server: the passwords must match the volumes.

## Images and promotion

CI publishes every merge into `dev` as `:sha-<commit>` and, when the merge contains a `fix:`/`feat:` commit, as `:X.Y.Z`. The server never
follows `dev`: it pulls `:prod`, which the *Promote* workflow points at the newest release when `dev` is merged into `main` (see the README,
"Releases and versioning"). Nothing is built on the server.

**The frontend needs the public address at build time.** The browser calls the backend and auth-service through the site itself, and the
frontend image has these addresses compiled in. Set the repository variable `RAGULATE_PUBLIC_URL` (GitHub: *Settings → Secrets and
variables → Actions → Variables*) to `https://ragulate.134.60.71.165.nip.io`, without a trailing slash, **before** the release that
goes to prod is built. Without it the image keeps the `localhost` defaults and the site cannot log in.

**First promotion:**

1. Merge the deployment change into `dev`; wait for the CI run on `dev` to finish (it publishes the release `X.Y.Z` of the images).
2. Open a pull request `dev` → `main` titled `chore: promote dev to main` and merge it with **Create a merge commit**. The *Promote* workflow
   then sets `:prod` on the images of that release.
3. Check that the three images carry the tag:

   ```bash
   for i in backend rag frontend; do docker buildx imagetools inspect ghcr.io/dbis-legal-llms/ragulate-$i:prod | head -3; done
   ```

   (needs a Docker login to ghcr.io; or look at the package versions on GitHub). To put another version on prod, or to roll back, run *Promote*
   by hand from `main` and enter the version.

## Install

Everything here runs on the server, as the account that owns `/srv/gripl`. `main` must already contain `deploy/ragulate/` (the first promotion
above), because the stack follows `main`.

1. **auth-service must expose its registration route.** Registration is a call from the browser to auth-service, which RAGulate routes over its
   own site. That needs the service declared to Traefik: in `/srv/gripl/prod/auth/.env` set `AUTH_EXPOSE=true`, then run
   `docker compose up -d` in `/srv/gripl/prod/auth` (the auth container is recreated, a short interruption for GRIPL logins). The address
   `auth.invalid` it also gets is not reachable.
2. **Create the stack folder** (it clones the branch, links the compose file, creates `logs/`, copies `env.example` to `.env` and
   `rag.env.example` to `rag.env`, and changes nothing that exists):

   ```bash
   cd /srv/gripl
   bin/init-stack.sh prod/ragulate https://github.com/DBIS-Legal-LLMs/RAGulate_v2.git main deploy/ragulate/docker-compose.yml
   ```

3. **Fill in** `/srv/gripl/prod/ragulate/.env` and `rag.env` (hosts, `ALLOWED_CIDRS`, the secrets above).
4. **GHCR login.** The images are private. The account that runs the stacks is already logged in to ghcr.io for GRIPL
   (`~/.docker/config.json`); RAGulate uses the same login, if that token can read the new packages `ragulate-*` (a token with
   `read:packages` can read all private packages of the organisation its owner has access to). Check with step 5: a `denied` on pull means it cannot.
5. **Restore the knowledge graph before the first start**, see [corpus-restore.md](corpus-restore.md). Starting with empty volumes works but
   the corpus is then empty and re-ingesting it costs OpenRouter credit.
6. **Start:**

   ```bash
   cd /srv/gripl/prod/ragulate
   docker compose pull && docker compose up -d --wait
   docker compose ps
   ```

7. **Check:** `https://ragulate.<base>` from an allowed network shows the login; `/api/health` returns the version; from outside
   `ALLOWED_CIDRS` the answer is 403.

Day-to-day commands are the ones of GRIPL (`docker compose ps`, `logs --tail 80 <service>`, `docker stats --no-stream`), always from
`/srv/gripl/prod/ragulate`. Never add `-v` to `docker compose down`: it deletes the volumes.

## Update

The updater (`/srv/gripl/bin/update-stack.sh`) does the same here as for GRIPL: it refreshes the checkout, pulls `:prod` one service at a
time, and recreates only what changed, waiting until it is healthy. Prod is updated once a night at 03:00, like GRIPL prod:

```bash
unit="dbis-update@$(systemd-escape --path /srv/gripl/prod/ragulate).timer"
sudo mkdir -p "/etc/systemd/system/$unit.d"
printf '[Timer]\nOnBootSec=\nOnUnitActiveSec=\nOnCalendar=\nOnCalendar=*-*-* 03:00:00\nPersistent=true\n' | sudo tee "/etc/systemd/system/$unit.d/override.conf" >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now "$unit"
systemctl list-timers 'dbis-update@*'
```

The list must show `NEXT` at 03:00 tomorrow for this stack. To update right away: `/srv/gripl/bin/update-stack.sh /srv/gripl/prod/ragulate`.
Look at the last lines: `applied changes` lists what was restarted; `BACKUP FAILED` means nothing was touched.

**Backups are not automatic yet for this stack**; see [server-backup.md](server-backup.md). Until they are, take a manual backup before every
release goes to prod, or leave the timer off and update by hand.

## Error logs

The compose file mounts `/srv/gripl/prod/ragulate/logs` into the backend as `/app/logs` and sets `LOG_DIR=/app/logs`, the same wiring as
GRIPL's services. The RAGulate backend does not write a daily error file yet (issue #167), so the folder stays empty until it does; until then use
`docker compose logs --tail 80 ragulate-backend`.
