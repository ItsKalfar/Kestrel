# Kestrel

Kestrel is a face-search API for Indian wedding and event photo platforms (guests upload a selfie and get their photos), offered at flat pricing instead of per-request like AWS Rekognition.
Searches are scoped per event.
Face models are free/open (benchmark pending).
Biometric data: never log or commit photos, selfies, face crops or embeddings.

## Project context

Snapshots of Linear; each file states its date. Linear is the source of truth; read the relevant file before working in that area.

- `docs/product.md`: goal, pricing rationale, privacy, requirements, open questions
- `docs/decisions.md`: stack choices so far and rejected alternatives
- `docs/models.md`: face model shortlist and license risk
- `docs/cost-model.md`: Rekognition baseline and self-hosted costs
- `docs/roadmap.md`: milestones, M1 issues, dependencies
- `docs/workflow.md`: statuses, labels, issue template

## Layout

- `packages/core`: shared library `kestrel-core`
- `apps/api`: `kestrel-api` (FastAPI, app at `kestrel_api.main:app`)
- `apps/worker`: `kestrel-worker`
- `apps/bench`: `kestrel-bench`
- `apps/web`: Next.js, package name `web`

Python is a uv workspace (Python 3.14); `apps/web` is a pnpm workspace.

**Rule:** shared code goes in `packages/core`. Apps never import from each other.

## Commands

- `uv sync --all-packages` (install every workspace member; needed before pyright)
- `uv run --package <name> ...`
- `uv run ruff check .`
- `uv run pyright`
- `uv run pytest`
- `pnpm --filter web <dev|build|lint>`
- `docker build -f apps/<app>/Dockerfile -t kestrel-<app> .` (`api` and `worker`)
- `docker compose up -d` (or `podman compose up -d`): local SeaweedFS S3 at `http://localhost:8333` with bucket `kestrel-dev`, standing in for R2. `cp .env.example .env` for its settings; for R2, change only `.env`.
- `uv run python models/download.py` (face model weights into `models/`, never committed)
- `uv run --env-file .env --package kestrel-worker kestrel-worker index-event --event <id> <folder>` (index one event's photos)
- `uv run --env-file .env --package kestrel-api uvicorn kestrel_api.main:app` (API on port 8000; docs at `/docs`)

# Working with Linear issues
- Read the full Linear issue before starting. Treat Acceptance criteria and Out of scope as binding.
- Use the branch name from the issue (gitBranchName). One issue, one branch, one pull request.
- Put the issue identifier in the PR title, for example "SAG-12: add benchmark harness".
- Do not expand scope. If something adjacent needs doing, open a new issue and link it.
- If the spec is ambiguous or incomplete, comment on the issue with the specific questions and move it to Needs Spec. Do not guess.
- Run the tests and linters named in the Test plan before opening the PR.
- Never add secrets, credentials or customer data to the repo, issues or logs.
- When the PR is open, move the issue to In Review.
