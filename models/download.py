"""Download the face model weights into this folder and check their SHA-256.

    uv run python models/download.py

Weights are never committed (`*.onnx` is in .gitignore). Licenses: see README.md here.
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
# opencv_zoo commit both files are pinned to (main on 2026-11-28).
ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models"
WEIGHTS = {
    "face_detection_yunet_2026may.onnx": (
        f"{ZOO}/face_detection_yunet/face_detection_yunet_2026may.onnx",
        "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0",
    ),
    "face_recognition_sface_2021dec.onnx": (
        f"{ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
}


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main() -> int:
    for name, (url, expected) in WEIGHTS.items():
        path = HERE / name
        if path.exists() and sha256(path) == expected:
            print(f"ok       {name}")
            continue
        print(f"download {name}")
        partial = path.with_suffix(".part")
        urllib.request.urlretrieve(url, partial)
        if (got := sha256(partial)) != expected:
            partial.unlink()
            print(f"error: {name} has SHA-256 {got}, expected {expected}", file=sys.stderr)
            return 1
        partial.replace(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
