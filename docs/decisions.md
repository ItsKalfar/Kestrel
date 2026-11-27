# Stack decisions so far

> Snapshot of Linear, 2026-11-27. Source: SAG-10 comment, project description.
> This is **not** the final decision record (SAG-10). The model choice is pending the benchmark (SAG-8).

| Area | Choice | Why |
| -- | -- | -- |
| Scope | Face search only, per event, for Indian wedding and event platforms | Owner's call; a small per-event gallery helps free models |
| Models | Free/open: SFace or OpenVINO 0095 to ship; AdaFace R100 and InsightFace as internal ceiling; Rekognition baseline | No paid license; legal view needed on training-data provenance |
| Language | Python 3.14 with uv | ML ecosystem; 3.14 wheels confirmed for onnxruntime, faiss-cpu, pyvips, OpenCV, NumPy |
| Inference | ONNX Runtime, CPU first (Graviton) | One runtime for every model; GPU later is a config change |
| Decode | pyvips shrink-on-load | Image decode is the biggest compute cost |
| Search | NumPy/faiss-cpu per event in RAM, fp16 vector files in R2, no vector DB | ~20k faces (about 20 MB) per event; SAG-9 to confirm |
| API | FastAPI, Rekognition-style endpoints | Easy switch for platforms already on Rekognition |
| Queue | Postgres-based (SKIP LOCKED) | No Redis or SQS to run |
| Database | Supabase Postgres, Mumbai, metadata only | ~$95–155/month cheaper than RDS Multi-AZ; no automatic failover accepted for now |
| Storage | Cloudflare R2 | Cheaper; free egress for platforms on R2 |
| Hosting | AWS Mumbai, ECS Fargate ARM; OpenTofu; GitHub Actions | No servers to patch; per-app deploys |
| Frontend | Next.js on Vercel (root directory `apps/web`) | The owner knows Next.js |
| Repo | One monorepo: `packages/core`, `apps/bench`, `apps/api`, `apps/worker`, `apps/web`, `infra` | Same core for benchmark and product |

Deploys: each app builds its own image with only its code; CI runs per path.

## Rejected

Kubernetes and Triton (overkill), Pinecone/Qdrant (not needed per event), Celery/Redis, Lambda (model cold starts),
microservices, HTMX frontend, training a model from scratch (no clean data).

## Not yet in the repo

As of 2026-11-27 the code is a skeleton: a `/health` endpoint, placeholder entry points and the Next.js starter.
ONNX Runtime, pyvips, faiss-cpu, the Postgres queue and `infra/` are not added yet.
