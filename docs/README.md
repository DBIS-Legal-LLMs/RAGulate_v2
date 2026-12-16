# RAGulate documentation

Short how-tos for running, changing and releasing RAGulate. The project overview and the quick start are in the [root README](../README.md).

Every change to code, CI or deployment also updates the pages it affects, in a separate commit of the same pull request into `dev`.

## Pages

| Page | Read it when you want to ... |
|---|---|
| [architecture.md](architecture.md) | understand the services, the path of a question, authentication, ports, data and volumes |
| [local-development.md](local-development.md) | set up and run RAGulate locally, ingest or reset the corpus, read logs, inspect Mongo and Neo4j |
| [develop-and-release.md](develop-and-release.md) | write commits and PRs, understand versions, promote a version to prod |
| [server-install.md](server-install.md) | install the server stack, set access and memory, enable the update timer |
| [server-operations.md](server-operations.md) | look at status and logs, restart, update now, roll back, find files on the server |
| [server-backup.md](server-backup.md) | back up and restore chats and the knowledge graph on the server |
| [corpus-restore.md](corpus-restore.md) | copy the local knowledge graph to the server |
| [troubleshooting.md](troubleshooting.md) | find the cause of a symptom |
| [handover.md](handover.md) | hand the system to a successor: access, secrets, the OpenRouter key, what is not automated |

There is no page on users and roles: accounts and roles belong to auth-service (see its README and GRIPL-v2's `docs/users-and-roles.md`), and RAGulate enforces no roles yet.
Older step-by-step guides and architecture notes are in [`Common/Backend/`](../Common/Backend/).
