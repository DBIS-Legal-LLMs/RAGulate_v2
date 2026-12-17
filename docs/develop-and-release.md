# Develop and release

RAGulate has **no dev environment on the server**: testing happens locally ([local-development.md](local-development.md)); the server runs prod only.
The branch `dev` is where changes are collected and released, not an environment, and no image is tagged `:dev`.

## Branches and pull requests

* Work on a feature branch (`feat/...`, `fix/...`, `docs/...`) and open a pull request into **`dev`**. CI builds all three images; nothing is published from a pull request. There are no automated tests yet.
* Merge feature PRs into `dev` with **Squash and merge**: the PR title becomes the one commit on `dev`, and the version is computed from it.
* Merge `dev` into `main` with **Create a merge commit**, never a squash. `main` only ever receives `dev`; do not open feature PRs against it.
* Documentation goes in a separate commit of the same pull request (one markdown file per commit); update the pages in `docs/` that your change touches.

## Commit messages and PR titles

[Conventional Commits](https://www.conventionalcommits.org); the PR title is checked by the `PR title` workflow.

| Prefix | Meaning | Version |
|---|---|---|
| `fix:` / `perf:` | bug fix, performance | patch (1.2.3 -> 1.2.4) |
| `feat:` | new feature | minor (1.2.3 -> 1.3.0) |
| `feat!:` (any type with `!`) or a `BREAKING CHANGE:` line | incompatible change | major (-> 2.0.0) |
| `chore:` `docs:` `refactor:` `test:` `ci:` `build:` | everything else | no release |

An optional scope is fine (`fix(backend): ...`). A change that must reach the server needs a `fix:`/`feat:` commit; a `ci:` or `docs:` change makes no release and no new image version.

Implemented in: `.github/workflows/pr-title.yml`, `.github/scripts/next-version.sh`.

## What happens when a PR is merged into `dev`

1. CI computes the next version from the commits since the last tag.
2. The images `ragulate-backend`, `ragulate-rag` and `ragulate-frontend` are built and published to `ghcr.io/dbis-legal-llms/` as `:sha-<commit>`. If there is a `fix:`/`feat:` commit they are also published as `:X.Y.Z` (never overwritten), and the git tag `vX.Y.Z` and a GitHub **pre-release** are created.
3. The server does not follow `dev`.

The frontend image has the browser-facing addresses compiled in. CI takes them from the repository variable **`RAGULATE_PUBLIC_URL`** (for example `https://ragulate.<base>`, no trailing slash; GitHub: *Settings -> Secrets and variables -> Actions -> Variables*). If it is unset, the image keeps the `localhost` defaults and a deployment cannot log in ([troubleshooting.md](troubleshooting.md)). Change the variable, then release a new version; an existing image is never rebuilt.

Implemented in: `.github/workflows/ci.yml` (jobs `version`, `images`, `release`); the version is passed as the build argument `APP_VERSION`.

## Promote a version to prod

1. Wait until the CI run on `dev` has finished and the release exists (`gh release list`).
2. Open a pull request `dev` -> `main` titled `chore: promote dev to main` and merge it with **Create a merge commit**:

   ```bash
   gh pr create --base main --head dev --title "chore: promote dev to main" --body "Promote the newest release."
   ```

3. The **Promote** workflow runs on the push to `main`: it points `:prod` of all three images at the newest release (same digest, nothing rebuilt) and marks that release as the latest, normal one. If there is a `fix:`/`feat:` commit newer than the newest tag it stops with an error: wait for the release build and re-run it.
4. Check the tags (the images are public, no login needed):

   ```bash
   for i in backend rag frontend; do docker buildx imagetools inspect ghcr.io/dbis-legal-llms/ragulate-$i:prod | head -3; done
   ```

5. The server pulls `:prod` at its nightly run (03:00), or immediately: [server-operations.md](server-operations.md#update-now).

**First promotion.** `:prod` already exists since the first release (`v0.1.0`), but that frontend image was built before `RAGULATE_PUBLIC_URL` existed. Before the first real deployment: set the variable, merge a `fix:`/`feat:` change into `dev` so a new version is built, then promote as above and check that the frontend image of that version is the one on `:prod`.

**Roll prod to another version** (forward or back): run *Promote* by hand from `main` and enter the version:

```bash
gh workflow run promote.yml --ref main -f version=0.1.1
gh run watch
```

Then update the server ([server-operations.md](server-operations.md#roll-back)). The workflow refuses versions that have no release tag.

Implemented in: `.github/workflows/promote.yml`.

## Where to see the version

* GitHub **Releases** (pre-release = published, not on prod yet).
* `GET /api/health` of the backend and `GET /api/health` of ragulate-rag, field `version`; `local` for a local build.
* The sidebar footer of the frontend (`v1.2.3`; a local build shows the `package.json` version).
