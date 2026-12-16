# Server operations

Day-to-day work on the server (SSH, university network or VPN). The server is shared with GRIPL and auth-service; the shared parts (Traefik, networks, the updater scripts, the HTTPS certificate) are described in GRIPL-v2's `deploy/README.md` and `docs/server-operations.md`.
First installation, backups and the corpus restore have pages of their own and are not repeated here:

* [server-install.md](server-install.md): install, access, memory, secrets, the updater timer
* [server-backup.md](server-backup.md): back up and restore Mongo and the knowledge graph
* [corpus-restore.md](corpus-restore.md): copy the local corpus to the server

## Where things are

```
/srv/gripl/bin/                      updater scripts (init-stack.sh, update-stack.sh), shared with GRIPL
/srv/gripl/prod/ragulate/
  compose.yaml                       link to repo/deploy/ragulate/docker-compose.yml
  .env  rag.env                      configuration and secrets (not in git)
  logs/                              mounted into the backend as /app/logs (see Error logs)
  repo/                              checkout of this repository, branch main
/srv/gripl/backups/prod/ragulate/    automatic backups, once the updater supports this stack
```

Services: `ragulate-frontend`, `ragulate-backend`, `ragulate-rag`, `ragulate-neo4j`, `ragulate-mongo`. Always run `docker compose` from `/srv/gripl/prod/ragulate`; after editing `.env` apply it with `docker compose up -d`.

## Look at what is running

```bash
cd /srv/gripl/prod/ragulate
docker compose ps                                  # state and health
docker compose logs --tail 80 ragulate-backend
docker compose logs -f ragulate-rag                # follow, Ctrl+C to leave
docker stats --no-stream; free -h; df -h /srv/gripl
curl -s https://ragulate.<base>/api/health         # version of the backend (from an allowed network)
```

Look into the databases (nothing is published; go through the container):

```bash
docker compose exec ragulate-mongo sh -c 'mongosh -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin ragulate_db'
docker compose exec ragulate-neo4j sh -c 'cypher-shell -u neo4j -p "${NEO4J_AUTH#neo4j/}" "MATCH (n) RETURN count(n)"'
```

## Restart and stop

```bash
docker compose restart ragulate-backend      # one service
docker compose up -d                         # apply a changed .env or compose file
docker compose down                          # stop the stack, data stays. Never add -v: it deletes the volumes
```

## Update now

The updater normally runs at 03:00 ([server-install.md](server-install.md#update)). To have a promoted version live at once:

```bash
/srv/gripl/bin/update-stack.sh /srv/gripl/prod/ragulate
```

It refreshes the checkout, pulls `:prod`, and recreates what changed. `applied changes` in the output lists what was restarted; `BACKUP FAILED` means nothing was touched. Until the updater knows this stack's databases it takes **no** backup ([server-backup.md](server-backup.md)): make one first.

Timer on or off, and its state:

```bash
unit="dbis-update@$(systemd-escape --path /srv/gripl/prod/ragulate).timer"
sudo systemctl enable --now "$unit"      # on
sudo systemctl disable --now "$unit"     # off
systemctl list-timers 'dbis-update@*'    # next run
journalctl -u 'dbis-update@*' -n 30      # log
```

## Roll back

Put the previous version on `:prod` and update (the data is not rolled back; restore a backup if a release changed it):

```bash
gh workflow run promote.yml --ref main -f version=<previous version>      # from any machine with gh
/srv/gripl/bin/update-stack.sh /srv/gripl/prod/ragulate                   # on the server
```

To pin a version on the server only, set `IMAGE_TAG=<version>` in `.env` and run `docker compose up -d`; remember to set it back to `prod`, or the stack ignores later promotions.

## Memory

The limits (`MEM_*` in `.env`) add up to about 4 GB; they are estimates. `docker stats --no-stream` shows use; a service killed for memory shows `OOMKilled` in `docker inspect <container> --format '{{.State.OOMKilled}}'` and a growing restart count in `docker compose ps`. Check `free -h` before raising a limit: the server's 11 GiB are shared with GRIPL prod and dev.

## Who may reach it

`ALLOWED_CIDRS` in `.env` (comma-separated networks, enforced by Traefik); outside them the answer is 403. Keep it to the university network until per-user keys exist (issue #113). After a change: `docker compose up -d`.

## Error logs

The compose file mounts `logs/` into the backend and sets `LOG_DIR=/app/logs`, as GRIPL does. The RAGulate backend does not write the daily error file yet (issue #167); until then use `docker compose logs --tail 200 ragulate-backend`. Container logs rotate (10 MB x 5 files per container). Once the file logging exists, files appear as `logs/ragulate-backend-errors-<date>.log` and this section needs the grep examples of GRIPL's page.

## Renew the HTTPS certificate, new IP

The certificate and the private CA belong to the shared Traefik stack; the procedure is in GRIPL's `docs/server-operations.md`. RAGulate's host `ragulate.<base>` is covered by the wildcard of that certificate. If the server's base domain changes (new IP), also change `RAGULATE_HOST` in `.env`, the repository variable `RAGULATE_PUBLIC_URL`, release a new frontend version and promote it ([develop-and-release.md](develop-and-release.md)).
