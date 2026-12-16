# Restore the corpus on the server

The knowledge graph (about 700 MB: the Neo4j volume and the LightRAG working directory) is copied from the local Docker volumes instead
of being ingested again, which would cost OpenRouter credit. It is a one-time step before the first start of the server stack.

Two things must match between the local setup and the server:

* **The embedding model and dimension** of `rag.env` (`EMBEDDING_MODEL`, `EMBEDDING_DIM`) must be the ones the corpus was ingested with. The
  example uses the values of the local `.env.example`; compare them with the `.env` the ingestion ran with.
* **The Neo4j version.** The server pins `neo4j:5.26.30-community`; the local compose file uses the floating tag `neo4j:5-community`. A store written by a newer
  Neo4j cannot be opened by an older one, so check the local version first (step 1). If it is newer than 5.26.30, change the pin in
  `deploy/ragulate/docker-compose.yml` (and say so in the pull request) instead of downgrading the data.

## On the local machine

The local volume names start with the compose project name, which for `Backend/docker-compose.yml` is the folder name; list them with
`docker volume ls | grep ragulate` and use the real names below (expected: `backend_ragulate_neo4j_data`, `backend_ragulate_rag_working_dir`).

1. Check the version and note the size of the graph, to compare later:

   ```bash
   cd Backend
   docker compose exec ragulate-neo4j neo4j --version
   docker compose exec ragulate-neo4j cypher-shell -u neo4j -p ragulate-rag-2026 'MATCH (n) RETURN count(n)'
   ```

2. Stop the two services for a clean copy, archive both volumes, start them again:

   ```bash
   docker compose stop ragulate-rag ragulate-neo4j
   mkdir -p ~/ragulate-corpus
   docker run --rm -v backend_ragulate_neo4j_data:/from:ro -v ~/ragulate-corpus:/to alpine:3 tar -C /from -czf /to/neo4j-data.tar.gz .
   docker run --rm -v backend_ragulate_rag_working_dir:/from:ro -v ~/ragulate-corpus:/to alpine:3 tar -C /from -czf /to/rag-working-dir.tar.gz .
   docker compose start ragulate-neo4j ragulate-rag
   ```

3. Copy to the server (the file names must stay as they are):

   ```bash
   scp ~/ragulate-corpus/neo4j-data.tar.gz ~/ragulate-corpus/rag-working-dir.tar.gz <user>@<server>:ragulate-corpus/
   ```

   (create `~/ragulate-corpus` on the server first.)

## On the server

The stack folder exists and `.env` / `rag.env` are filled in ([server-install.md](server-install.md)). Nothing is running yet.

1. **Create the volumes without starting anything**, then fill them:

   ```bash
   cd /srv/gripl/prod/ragulate
   docker compose pull && docker compose up --no-start
   docker compose stop
   for v in neo4j-data rag-working-dir; do docker run --rm -v ragulate-prod_$v:/to -v ~/ragulate-corpus:/from:ro alpine:3 sh -c "find /to -mindepth 1 -delete && tar -C /to -xzf /from/$v.tar.gz"; done
   ```

2. **Start Neo4j with the password the data still has.** The database inside the volume keeps the password of the local setup
   (`ragulate-rag-2026`, which is also written in the repository's local compose file and therefore must not stay). In `.env` set
   `NEO4J_PASSWORD=ragulate-rag-2026` for this step only, then:

   ```bash
   docker compose up -d --wait ragulate-neo4j
   ```

3. **Change the password** to the new secret (the value must not contain a single quote):

   ```bash
   NEW='the-new-password'
   docker compose exec ragulate-neo4j cypher-shell -u neo4j -p ragulate-rag-2026 "ALTER CURRENT USER SET PASSWORD FROM 'ragulate-rag-2026' TO '$NEW'"
   ```

   Put the same `$NEW` into `NEO4J_PASSWORD` in `.env`. (`NEO4J_AUTH` only sets a password on an empty database, so changing `.env` alone would
   leave the old one valid and make the health check fail.)

4. **Start everything** and compare with the local numbers:

   ```bash
   docker compose up -d --wait
   docker compose exec ragulate-neo4j cypher-shell -u neo4j -p "$NEW" 'MATCH (n) RETURN count(n)'
   ```

   The count must equal the one noted locally. Then ask one question in the chat and check that the answer cites sources; the first query
   after a start is slow.

5. Delete the archives (`rm -r ~/ragulate-corpus` on both machines) once the stack is running and a backup of the new state exists
   ([server-backup.md](server-backup.md)).

If the restore went wrong, the volumes can be emptied again and filled afresh: repeat step 1 after `docker compose down` (without `-v` the
other volumes stay).
