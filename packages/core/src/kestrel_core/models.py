"""YuNet face detector and SFace embedder on ONNX Runtime (CPU).

Weights: `models/download.py`. Pre- and post-processing follow OpenCV's
FaceDetectorYN and FaceRecognizerSF, which use the same OpenCV Zoo models.
"""

from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

from kestrel_core.pipeline import Face

# Where SFace expects the 5 landmarks in its 112×112 input (the standard ArcFace layout).
SFACE_TEMPLATE = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]],
    dtype=np.float64,
)
# OpenCV Zoo's sface.py: cosine similarity at or above this means the same person.
SFACE_COSINE_THRESHOLD = 0.363

# Weight files from models/download.py, and the name stored with every event index they produce.
YUNET_FILE = "face_detection_yunet_2026may.onnx"
SFACE_FILE = "face_recognition_sface_2021dec.onnx"
MODEL = "yunet-2026may+sface-2021dec"


def _session(path: str | Path) -> ort.InferenceSession:
    options = ort.SessionOptions()
    options.log_severity_level = 3  # errors only: the SFace file logs one harmless warning per weight
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


class YuNet:
    """Finds faces of about 10–300 px. Larger photos should be shrunk first (see decode)."""

    STRIDES = (8, 16, 32)

    def __init__(self, path: str | Path, score_threshold: float = 0.6, nms_threshold: float = 0.3, top_k: int = 5000):
        self.session = _session(path)
        self.outputs = [o.name for o in self.session.get_outputs()]
        self.score_threshold = score_threshold
        self.nms_threshold = nms_threshold
        self.top_k = top_k

    def detect(self, image: np.ndarray) -> list[Face]:
        h, w = image.shape[:2]
        # The network needs sides divisible by 32: pad bottom and right with black.
        ph, pw = -(-h // 32) * 32, -(-w // 32) * 32
        blob = np.zeros((1, 3, ph, pw), np.float32)
        blob[0, :, :h, :w] = image[:, :, ::-1].transpose(2, 0, 1)  # RGB -> BGR, HWC -> CHW; pixels stay 0–255
        out = {k: np.asarray(v) for k, v in zip(self.outputs, self.session.run(None, {"input": blob}), strict=True)}

        boxes, scores, points = [], [], []
        for s in self.STRIDES:
            cols = pw // s
            row, col = np.divmod(np.arange((ph // s) * cols), cols)  # one anchor per grid cell, row-major
            cls = np.clip(out[f"cls_{s}"][0, :, 0], 0, 1)
            obj = np.clip(out[f"obj_{s}"][0, :, 0], 0, 1)
            scores.append(np.sqrt(cls * obj))
            b = out[f"bbox_{s}"][0]
            size = np.exp(b[:, 2:4]) * s
            centre = (np.stack([col, row], 1) + b[:, :2]) * s
            boxes.append(np.hstack([centre - size / 2, size]))
            points.append((out[f"kps_{s}"][0].reshape(-1, 5, 2) + np.stack([col, row], 1)[:, None]) * s)
        box, score, pts = np.concatenate(boxes), np.concatenate(scores), np.concatenate(points)

        keep = cv2.dnn.NMSBoxes(box.tolist(), score.tolist(), self.score_threshold, self.nms_threshold, top_k=self.top_k)
        return [
            Face(
                box=(float(box[i, 0]), float(box[i, 1]), float(box[i, 2]), float(box[i, 3])),
                landmarks=tuple((float(x), float(y)) for x, y in pts[i]),  # pyright: ignore[reportArgumentType]
                score=float(score[i]),
            )
            for i in np.asarray(keep, dtype=int).reshape(-1)
        ]


def similarity_transform(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """2×3 matrix (rotation, uniform scale, shift) mapping src points onto dst, least squares (Umeyama)."""
    src_mean, dst_mean = src.mean(0), dst.mean(0)
    s, d = src - src_mean, dst - dst_mean
    u, sigma, vt = np.linalg.svd(d.T @ s / len(src))
    sign = np.array([1.0, -1.0 if np.linalg.det(u) * np.linalg.det(vt) < 0 else 1.0])
    rotation = u @ np.diag(sign) @ vt
    scale = (sigma * sign).sum() / s.var(0).sum()
    return np.hstack([scale * rotation, (dst_mean - scale * rotation @ src_mean)[:, None]])


def align(image: np.ndarray, face: Face) -> np.ndarray:
    """Crop and rotate a face to the 112×112 RGB layout SFace expects."""
    matrix = similarity_transform(np.array(face.landmarks, np.float64), SFACE_TEMPLATE)
    return cv2.warpAffine(image, matrix, (112, 112), flags=cv2.INTER_LINEAR)


class SFace:
    """Aligned 112×112 RGB face -> unit-length 128-d float32 vector."""

    def __init__(self, path: str | Path):
        self.session = _session(path)

    def embed(self, face: np.ndarray) -> np.ndarray:
        blob = face.astype(np.float32).transpose(2, 0, 1)[None]  # pixels stay 0–255, RGB
        vector = np.asarray(self.session.run(None, {"data": blob})[0])[0]
        return (vector / np.linalg.norm(vector)).astype(np.float32)
