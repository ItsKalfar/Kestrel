# Kestrel

A face-search API for Indian wedding and event photo platforms: a guest uploads a selfie and gets every photo they appear in.
Searches are scoped to one event, and pricing is flat instead of per request.

## Status

Early development. See [docs/roadmap.md](docs/roadmap.md).

- **Works:** face detection (YuNet), alignment and embedding (SFace) on ONNX Runtime, indexing one event's photos from a local folder, selfie search within an event (`POST /events/{event_id}/search`), and a demo page in `apps/web` to search an event with a selfie.
- **Not yet:** API keys, rate limits, deletes, a job queue, and model benchmarking (the bench CLI only prints its plan). All known gaps are tracked in Linear (SAG-27).
- **Not tested:** accuracy across different photos of the same person. So far the selfie was always cut from the indexed photo itself.

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/)
- libvips (`brew install vips`, or `apt-get install libvips-dev`)
- Docker or Podman, for local S3 storage
- Node.js and pnpm, only for `apps/web`

With Podman, use `podman compose` wherever this file says `docker compose`.

## Quick start

```sh
uv sync --all-packages
cp .env.example .env                  # defaults point at local storage
docker compose up -d                  # SeaweedFS S3 on localhost:8333, bucket kestrel-dev
uv run python models/download.py      # model weights, checked by SHA-256

# index a folder of JPEG/PNG photos as one event
uv run --env-file .env --package kestrel-worker kestrel-worker index-event --event demo ./photos
```

To use Cloudflare R2 instead of local storage, change only `.env`.

Run the API (port 8000, docs at `/docs`):

```sh
uv run --env-file .env --package kestrel-api uvicorn kestrel_api.main:app --reload
```

In a second terminal, run the demo page:

```sh
pnpm install
pnpm --filter web dev
```

Open http://localhost:3000, enter the event ID (`demo` above) and choose a selfie.

## Layout

| Path | Package | Contents |
| -- | -- | -- |
| `packages/core` | `kestrel-core` | Shared library: decode, models, indexing, search |
| `apps/api` | `kestrel-api` | FastAPI service |
| `apps/worker` | `kestrel-worker` | Background jobs (event indexing) |
| `apps/bench` | `kestrel-bench` | Face model benchmark |
| `apps/web` | `web` | Next.js app |

Shared code goes in `packages/core`. Apps never import from each other.

## Development

```sh
uv run ruff check .
uv run pyright
uv run pytest
pnpm --filter web lint
pnpm --filter web build
```

Linear is the source of truth for work; [docs/workflow.md](docs/workflow.md) covers statuses and issue format.

## Privacy

Face data is biometric. Never log or commit photos, selfies, face crops or embeddings.
See [docs/product.md](docs/product.md).

## Docs

- [Product](docs/product.md)
- [Decisions](docs/decisions.md)
- [Face models and license risk](docs/models.md)
- [Cost model](docs/cost-model.md)
- [Roadmap](docs/roadmap.md)
- [Model weights and their licenses](models/README.md)
