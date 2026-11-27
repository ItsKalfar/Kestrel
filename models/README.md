# Face model weights

`uv run python models/download.py` puts the weights here and checks their SHA-256. They are never committed.

Both files come from the [OpenCV Zoo](https://github.com/opencv/opencv_zoo), pinned to commit `48b10fa505aeb51fbd127fc60a5c660040e823b7`.
Licenses were read from each model folder's `LICENSE` file on 2026-11-28.

| File | Role | License | Notes |
| -- | -- | -- | -- |
| `face_detection_yunet_2026may.onnx` | Detector (YuNet) | MIT, "Copyright (c) 2020 Shiqi Yu" | Dynamic input size. README: detects faces of about 10×10 to 300×300 px. |
| `face_recognition_sface_2021dec.onnx` | Embedder (SFace) | Apache 2.0 | MobileFaceNet trained with the SFace loss, 128-d output. The README does not say which dataset it was trained on. |

A permissive license on the weights does not settle where the training data came from (`docs/models.md`).
Get the legal view in SAG-16 before launch.

Match threshold: OpenCV Zoo's `sface.py` uses cosine similarity 0.363 (or L2 distance 1.128).
