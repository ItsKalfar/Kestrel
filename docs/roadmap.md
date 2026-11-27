# Roadmap

> Snapshot of Linear, 2026-11-27. Statuses change; check Linear before relying on them.

## Milestones

| Milestone | Target | Scope |
| -- | -- | -- |
| M1: Discovery and stack decision | 2026-12-03 | Platform requirements, Rekognition cost baseline, benchmark of free models on real wedding photos, stack decision record. No production code until done (repo skeleton and benchmark harness are allowed). |
| M2: Face pipeline | none | Decode, tiled detection, alignment, embedding, per-event clustering and matching with per-event thresholds. |
| M3: Event ingestion and per-event index | none | Ingest thousands of photos within the delivery window, per-event vectors in R2, selfie search from memory, deletes for images and people. |
| M4: Search API and ops | none | Rekognition-style public API (collections = events, IndexFaces, SearchFacesByImage, DeleteFaces), API keys, rate limits, usage metering for capacity tiers, metrics, deployment, cost tracking. |
| M5: Platform pilot | none | One or two platforms on real events; compare cost and accuracy with Rekognition; collect feedback. |

## M1 issues

All are `human-only` and in Todo. M2–M5 have no issues yet; SAG-10 drafts the M2 ones.

| Issue | Priority | Type | Title |
| -- | -- | -- | -- |
| SAG-5 | High | Spike | Define requirements with wedding and event photo platforms |
| SAG-6 | High | Spike | Build Rekognition face-search cost model as the baseline (v1 done) |
| SAG-10 | High | Docs | Write the stack decision record |
| SAG-15 | High | Chore | Get consented wedding photos for the face benchmark |
| SAG-7 | Medium | Spike | Shortlist free face detection and recognition models (v1 done) |
| SAG-8 | Medium | Chore | Build face benchmark harness on real wedding photos |
| SAG-9 | Medium | Spike | Per-event face search without a vector database |
| SAG-16 | Medium | Spike | Privacy and legal review for face search |
| SAG-11 | Low | Chore | Create the kestrel repo and add the CLAUDE.md conventions |

## Dependencies

- SAG-15 blocks SAG-8 (the only formal blocking relation).
- SAG-8 also depends on SAG-11 (repo). It can become `agent-ok` once SAG-15 and SAG-11 are done.
- SAG-10 is blocked by requirements, cost model, shortlist, benchmark and index work (SAG-5–9, per its notes).
- SAG-6 needs SAG-5 and SAG-8 to confirm its assumptions.

## Acceptance criteria summary

Read the full issue before starting; this is a summary.

**SAG-8, benchmark harness**
- `packages/core` holds the pipeline behind a model interface: decode (pyvips shrink-on-load), detect (tiled), align, embed (ONNX Runtime), cluster and match.
- `apps/bench` CLI runs any model and lever combination, for example `kestrel bench --models sface,adaface --levers tiling,flip,cluster`.
- Levers switch on one at a time: crop from original, tiled detection, quality filtering, flip averaging, multiple selfies, per-event clustering, per-event threshold.
- Rekognition runs on the same set as the baseline.
- Report: recall at 99% precision per guest, broken down by face size and pose; faces per second; cost per wedding.
- Reproducible with one command; running twice gives the same results; unit tests for core interfaces.
- A simple labeling page to confirm or split face clusters.
- Uses Typer. Out of scope: production API and ingestion queue.
- Note: the issue's example command is `kestrel bench`, but the package's current entry point is `kestrel-bench`.

**SAG-9, search without a vector database**
- Latency of exact search (NumPy or faiss flat, fp16) for cold load from R2 and warm search, at 5k, 20k and 50k faces.
- Memory per API node for the expected number of active events.
- Brief comparison with pgvector and a managed option (Pinecone: $50/month minimum, $0.33/GB-month).
- A recommendation with reasons. Out of scope: ingestion.

**SAG-10, decision record**
- Language, models, serving, index and hosting chosen, with reasons and rejected alternatives.
- Cost model and benchmark results linked; M2 issues drafted with acceptance criteria.

**SAG-11, repo**
- GitHub repo exists, CLAUDE.md template committed, repo connected to Linear through the GitHub integration.
- Test: open a throwaway branch from an issue and confirm the issue links to it.
- The repo and CLAUDE.md exist; the Linear connection has not been verified. Still in Todo.
- [Monorepo setup guide](https://claude.ai/artifact/6GRG5eoTQhAxneroyXiBAL). The files in this repo are newer than the guide's snippets.

**SAG-15, benchmark data**
- 3–5 real weddings, with written permission covering internal benchmarking and deletion after use.
- 50–100 guests per wedding labeled (2–3 selfie-style queries each), by cluster confirmation.
- Stored only in a private R2 bucket with a manifest; nothing in git. The harness loads it from the manifest.
- Photos need to cover heavy makeup, veils and turbans, stage lighting and crowd shots.
- Out of scope: training or fine-tuning.

SAG-5, SAG-6, SAG-7 and SAG-16 are covered in [product.md](product.md), [cost-model.md](cost-model.md) and [models.md](models.md).
Out of scope for SAG-7 is running benchmarks (SAG-8). Out of scope for SAG-16 is implementing delete endpoints (M3/M4);
its output is a short note linked from the decision record.
