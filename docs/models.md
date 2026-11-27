# Face models: shortlist v1

> Snapshot of Linear, 2026-11-27. Source: SAG-7 (description and comment).
> "Verified" = read from the project page that day. "Memory" = not re-read.

| Model | Role | Accuracy (project's own numbers) | Size | License notes |
| -- | -- | -- | -- | -- |
| YuNet (OpenCV Zoo) | detector | not verified | tiny, fast CPU | MIT (memory); weak on tiny faces, use tiling |
| SFace (OpenCV Zoo) | recognizer | LFW ~99.4 (memory) | MobileFaceNet-class, 128-d | Apache 2.0 (memory); training data not verified |
| OpenVINO face-reidentification-retail-0095 | recognizer | LFW 99.47 (verified) | 1.1M params, 256-d (verified) | not stated on page; ask Intel about provenance |
| EdgeFace base | recognizer | LFW 99.83, CFP-FP 97.0, AgeDB 97.6 (verified) | 18M params | license file not read; possibly research-only |
| AdaFace R100 (WebFace12M) | recognizer | IJB-C 97.66 at 1e-4 (verified) | ~65M params, 512-d | code MIT; weights on research-only data |
| GhostFaceNets | recognizer | IJB-C 94.94 at 1e-4 (verified) | small, 512-d | trained on MS1M (research-only) |
| InsightFace buffalo_l | detector + recognizer | top tier | not listed | non-commercial; commercial license is a custom quote |

All run on ONNX Runtime, CPU first.

## Recommendation

- Ship on SFace or OpenVINO 0095 (detector: YuNet).
- Benchmark AdaFace R100 and InsightFace internally as the accuracy ceiling only.
- Rekognition is the baseline.
- Running cost is not a constraint: even AdaFace R100 is about $0.01–0.05 per wedding.

The final choice waits for the benchmark (SAG-8).

## License risk

Nearly all open face weights were trained on research-only datasets (MS1M, WebFace, VGGFace2, CASIA).
A permissive tag on the weights does not settle provenance. Get a legal view before launch (SAG-16).

## Still open (SAG-7)

- A human must confirm weights license and training-data provenance for each shippable candidate. The OpenCV Zoo and InsightFace pages could not be fetched automatically.
- Request an InsightFace commercial license quote as a fallback (recognition-oss-pack@insightface.ai).
