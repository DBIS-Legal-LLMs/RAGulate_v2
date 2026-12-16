# Local development

Run RAGulate on your machine. There is no dev environment on the server, so everything is tested here before it is released
([develop-and-release.md](develop-and-release.md)). Step-by-step guides for single tools are in
[`Common/Backend/Setup/`](../Common/Backend/Setup/); this page is the short path and links to them for detail.

## Prerequisites

* Docker with Compose; Node.js 20.10 or newer (`Frontend/next.config.mjs` needs it) and pnpm (`pnpm-lock.yaml` is the committed lock; `npm install --legacy-peer-deps` also works).
* An OpenRouter API key.
* A running auth-service ([its README](https://github.com/DBIS-Legal-LLMs/auth-service)), by default at `http://localhost:8100`.

## First setup

```bash
cp .env.example Backend/.env
cp Backend/ragulate-rag/.env.example Backend/ragulate-rag/.env
cp Frontend/.env.example Frontend/.env.local
```

Fill in the three files. The variables are listed in the root [README](../README.md#configuration) and commented in the example files. Notes:

* `Backend/.env`: `MONGO_URL=mongodb://mongodb:27017` (service name, for Docker), `AUTH_SERVICE_URL=http://host.docker.internal:8100` when auth-service runs in Docker on the same machine (compose adds the `host.docker.internal` mapping).
* `Backend/ragulate-rag/.env`: the LLM and embedding keys of the RAG service itself. `EMBEDDING_MODEL` and `EMBEDDING_DIM` must stay the same for the life of a corpus. Without `RERANK_BINDING=none` the service loads a local reranker model at start (large download, about 2 GB of memory).
* The local Neo4j password is written in `Backend/docker-compose.yml` (issue #155); the compose file overrides `NEO4J_URI` for the container.

## Run

```bash
cd Backend && docker compose up -d --build     # mongodb, backend, ragulate-rag, neo4j
cd ../Frontend && pnpm install && pnpm dev     # http://localhost:3000
```

Chat works without retrieval; to skip the RAG stack: `docker compose up -d mongodb backend`.
Check: `curl http://localhost:8000/api/health` returns `status`, `service` and `version` (`local`); the backend's API docs are at `http://localhost:8000/docs`.

## Ingest the corpus

The knowledge graph is empty after a fresh start. Ingestion reads `Backend/ragulate-rag/data/extracted` (37 texts), costs real LLM usage and takes hours. Run it **inside the container**, because the storage is in Docker volumes:

```bash
cd Backend && docker compose exec ragulate-rag python scripts/ingest.py
docker logs -f ragulate_rag
```

New PDFs are turned into text with `scripts/extract_pdfs.py`. There is no ingestion API and no way to reset or update a single document (issue #147).

**Reset the corpus:** stop the stack and delete the two volumes, then ingest again:

```bash
docker compose down
docker volume ls | grep ragulate               # note the exact names (prefix = the folder name)
docker volume rm <project>_ragulate_neo4j_data <project>_ragulate_rag_working_dir
```

The full local loop (per-service logs, Neo4j inspection, reset) is in [`9_Full_Local_Testing_Walkthrough.md`](../Common/Backend/Setup/9_Full_Local_Testing_Walkthrough.md).

## Logs

```bash
docker logs -f ragulate_backend_v2     # API, LLM calls, "ragulate-rag query failed" fallbacks
docker logs -f ragulate_rag            # retrieval and ingestion progress
docker logs -f ragulate_neo4j
```

## MongoDB and Neo4j by hand

```bash
docker exec -it ragulate_mongodb mongosh                       # then: use <MONGO_DB_NAME>; show collections
docker exec -it ragulate_neo4j cypher-shell -u neo4j -p <password from Backend/docker-compose.yml> 'MATCH (n) RETURN count(n)'
```

Neo4j browser: `http://localhost:7475`. More: [`7_MongoDB_Tutorial.md`](../Common/Backend/Setup/7_MongoDB_Tutorial.md), [`6_Docker_Service.md`](../Common/Backend/Setup/6_Docker_Service.md); GPU: [`5_Docker_GPU_Support.md`](../Common/Backend/Setup/5_Docker_GPU_Support.md). The Anaconda guides (`1_`-`3_`, `8_`) are for running the RAG service outside Docker.

## Building the production images locally

```bash
docker build -t ragulate-frontend:test \
  --build-arg NEXT_PUBLIC_AUTH_SERVICE_URL=http://localhost:8100 \
  --build-arg NEXT_PUBLIC_API_BACKEND=http://localhost:8000 Frontend
docker build -t ragulate-backend:test Backend
docker build -t ragulate-rag:test Backend/ragulate-rag
```

There are no automated tests yet (issue "Unit Tests"); a pull request is checked by building all three images.
