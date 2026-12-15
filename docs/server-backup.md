# Backup and restore on the server

What there is to lose in the `ragulate-prod` stack, and how to copy it. Run everything in `/srv/gripl/prod/ragulate`.

| Data | Where | Cost of losing it |
|---|---|---|
| Chats and folders | MongoDB database `ragulate_db` (volume `ragulate-prod_mongo-data`) | the users' work |
| Knowledge graph | volumes `ragulate-prod_neo4j-data` and `ragulate-prod_rag-working-dir` | a re-ingest of the corpus costs OpenRouter credit; they only belong together |
| Accounts | auth-service's MongoDB, backed up with the auth stack, not here | |
| `.env`, `rag.env` | the stack folder | the passwords must match the volumes; keep a copy elsewhere |

The model cache `ragulate-prod_huggingface-cache` is re-downloaded when missing and is not backed up.

## Automatic backup

The updater takes a backup before it replaces something that is running (GRIPL's `update-stack.sh`). It currently knows only GRIPL's and
auth-service's service names, so **it takes no backup for this stack yet** and just updates. Until it is extended, back up by hand before a release goes to prod
(the 03:00 run takes the new `:prod` on its own, so do it the evening before).

## Back up by hand

The files land in the home folder of the account; copy important ones elsewhere (`scp`), a backup on the same server does not protect against losing it.

```bash
# chats and folders
docker compose exec -T ragulate-mongo sh -c 'mongodump --quiet --archive --db ragulate_db -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin' > ~/ragulate-mongo-$(date +%F).archive
```
```bash
# knowledge graph (RAG and Neo4j are stopped for a clean copy, a few minutes)
docker compose stop ragulate-rag ragulate-neo4j
for v in neo4j-data rag-working-dir; do docker run --rm -v ragulate-prod_$v:/from:ro -v "$HOME":/to alpine:3 tar -C /from -czf /to/ragulate-$v-$(date +%F).tar.gz .; done
docker compose start ragulate-neo4j ragulate-rag
```

`ragulate_db` is the database name unless `MONGO_DB_NAME` in `.env` says otherwise.

## Restore

This **overwrites** the current data of that one system. Stop what uses it, restore, start it again.

```bash
# chats and folders
docker compose stop ragulate-backend
docker compose exec -T ragulate-mongo sh -c 'mongorestore --quiet --archive --drop --nsInclude "ragulate_db.*" -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin' < /path/to/ragulate-mongo.archive
docker compose start ragulate-backend
```
```bash
# knowledge graph: replaces both volumes with the archives named neo4j-data.tar.gz and rag-working-dir.tar.gz
docker compose stop ragulate-rag ragulate-neo4j
for v in neo4j-data rag-working-dir; do docker run --rm -v ragulate-prod_$v:/to -v /path/to/folder:/from:ro alpine:3 sh -c "find /to -mindepth 1 -delete && tar -C /to -xzf /from/$v.tar.gz"; done
docker compose start ragulate-neo4j ragulate-rag
```

The password stored inside the Neo4j volume is the one of the moment the backup was taken; if `NEO4J_PASSWORD` was changed since, Neo4j
will not become healthy with the current `.env`. For a restore that is the result of a bad release, roll the images back as well (run
*Promote* with the previous version, see [server-install.md](server-install.md)).
