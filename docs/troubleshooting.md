# Troubleshooting

Find the symptom, check the cause, apply the fix. Server commands run in `/srv/gripl/prod/ragulate` ([server-operations.md](server-operations.md)); local ones in `Backend/` ([local-development.md](local-development.md)).

| Symptom | Likely cause | What to do |
|---|---|---|
| Server: login or registration fails, the browser console shows requests to `http://localhost:8100` or `http://localhost:8000` | the frontend image was built without the repository variable `RAGULATE_PUBLIC_URL`, so the `localhost` defaults are compiled in | set the variable, release a new version (`fix:`/`feat:` commit), promote it ([develop-and-release.md](develop-and-release.md)); an existing image cannot be changed |
| Browser calls an old fixed IP address (`http://134.60.71.197:8000`) | older images fall back to this address when `NEXT_PUBLIC_API_BACKEND` was empty (issue #163) | same as above; build with the variable set |
| Answer 403 for everybody, or the site does not open | the client is outside `ALLOWED_CIDRS`, or the VPN is off | check `ALLOWED_CIDRS` in `.env`; connect to the university network |
| Certificate error after the server got a new IP | the host name `ragulate.<ip>.nip.io` and the CA are tied to the old IP | the shared Traefik stack needs a new CA and users must trust it (GRIPL's docs); then new `RAGULATE_HOST`, `RAGULATE_PUBLIC_URL` and a new frontend release |
| Registration answers 404 | auth-service is not declared to Traefik: `AUTH_EXPOSE` is not `true` in `/srv/gripl/prod/auth/.env`, or the service name differs | set `AUTH_EXPOSE=true`, `docker compose up -d` in the auth stack (this path is unverified on the server) |
| Login works, then every chat call fails with 401 | the backend cannot reach auth-service (`AUTH_SERVICE_URL=http://auth-service:8000` must be reachable on the `dbis-prod` network) or the token was issued by another auth-service | `docker compose logs ragulate-backend`; check that auth-service runs (`docker ps`) and that the backend is on the network `dbis-prod` |
| Login answers `429` for a minute | rate limit per client IP, on purpose | wait |
| CORS error in the browser console at login (local) | the frontend's origin is not in `CORS_ALLOWED_ORIGINS` of `Backend/.env` | add the origin (default `http://localhost:3000`) and restart the backend |
| Answers have no sources, log line `ragulate-rag query failed, falling back to plain chat` | ragulate-rag is down, still starting, unreachable, or timed out | `docker compose ps`, `logs ragulate-rag`; check `RAGULATE_RAG_URL` |
| RAG queries time out | a hybrid query on the full corpus takes 60-120 s or more, especially the first one after a start; the backend waits `RAGULATE_RAG_TIMEOUT` (180 s), the RAG service `RAG_QUERY_TIMEOUT` (300 s) | raise `RAGULATE_RAG_TIMEOUT` in `.env`; check memory and the LLM provider's speed |
| The knowledge graph is empty (`MATCH (n) RETURN count(n)` is 0) | nothing was ingested or restored in this environment | restore ([corpus-restore.md](corpus-restore.md)) or ingest ([local-development.md](local-development.md#ingest-the-corpus), costs credit) |
| Retrieval fails or returns nothing after a restore | `EMBEDDING_MODEL` / `EMBEDDING_DIM` in `rag.env` differ from the ones the corpus was ingested with | use the original values; otherwise re-ingest |
| `ragulate-neo4j` never becomes healthy after a restore or a password change | the password inside the volume differs from `NEO4J_PASSWORD` (`NEO4J_AUTH` only applies to an empty database) | follow steps 2 and 3 of [corpus-restore.md](corpus-restore.md); the same applies to the MongoDB root password and its volume |
| A secret in `.env` was changed after the database existed | the database keeps the password it was created with | put the old value back, or change the password inside the database |
| `ragulate-rag` or another container restarts in a loop, `OOMKilled` is `true` | memory limit too low, or the local reranker is on | `docker inspect <container> --format '{{.State.OOMKilled}}'`; keep `RERANK_BINDING=none` in `rag.env`; raise the `MEM_*` limit only after `free -h` |
| Image pull `denied` / `unauthorized` / `not found` | the image or tag does not exist (wrong `IMAGE_TAG`, promotion not run), or the packages were made private | check `IMAGE_TAG` and `gh run list --workflow Promote`; the packages are public, so if they were turned private, log in on the server with a read-only token (`read:packages`) |
| Image pull error `failed commit on ref layer-sha256...` | images pulled in parallel by an old updater | the current `update-stack.sh` pulls one at a time; update `/srv/gripl/bin` |
| The updater log says `BACKUP FAILED` | a backup step failed | nothing was updated; fix the cause (`df -h /srv/gripl`, `docker compose ps`) |
| Prod runs the wrong version | `IMAGE_TAG` pinned in `.env`, or the promotion did not run | check `IMAGE_TAG`; `gh run list --workflow Promote` |
| `logs/` is empty | the backend does not write the daily error file yet (issue #167) | use `docker compose logs ragulate-backend` |
| Local: a port is in use (3000, 8000, 8181, 7475, 7688, 27017) | another program or an earlier stack | stop it or change the published port in `Backend/docker-compose.yml` |
| Local: ingestion cannot see the graph, or the script is run on the host | the storage is in Docker volumes | run it inside the container: `docker compose exec ragulate-rag python scripts/ingest.py` |
| Local: backend cannot reach auth-service in Docker | wrong `AUTH_SERVICE_URL` | `http://host.docker.internal:8100` when auth-service runs in Docker on the same host |
| Local: containers unreachable while a VPN is connected | the VPN claims Docker's default subnets | give Docker other ranges (`default-address-pools` in `/etc/docker/daemon.json`) |
| Frontend does not start: syntax error in `next.config.mjs` | Node.js older than 20.10 | use a newer Node.js (nvm) |

If nothing here fits: `docker compose logs --tail 200 <service>` of the failing service, and the updater log (`journalctl -u 'dbis-update@*' -n 50`).
