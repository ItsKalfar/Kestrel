"""Per-event face index in S3-compatible storage (local SeaweedFS or R2).

Layout under `events/<event_id>/`:
    photos/<name>  the original photos
    faces.npy      fp16 unit vectors, one row per face (SAG-9)
    faces.json     {"model": ..., "faces": [{"photo", "box", "score"}, ...]}, entry N describes row N
"""

import io
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyvips

from kestrel_core.decode import decode
from kestrel_core.pipeline import Detector, Embedder, Face

PHOTO_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
EVENT_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


def event_prefix(event_id: str) -> str:
    """Storage prefix for an event. The ID becomes part of a storage path, so it is restricted."""
    if not EVENT_ID.fullmatch(event_id):
        raise ValueError("event ID must be 1–64 letters, digits, '-' or '_'")
    return f"events/{event_id}/"


@dataclass
class IndexSummary:
    photos: int = 0
    faces: int = 0
    photos_without_face: int = 0
    failed: list[str] = field(default_factory=list)  # file names that could not be read
    seconds: float = 0.0


def index_event(
    event_id: str,
    folder: Path,
    s3: Any,  # a boto3 S3 client, or anything with put_object, list_objects_v2 and delete_objects
    bucket: str,
    detector: Detector,
    embedder: Embedder,
    align: Callable[[np.ndarray, Face], np.ndarray],
    model: str,
    long_edge: int = 640,
) -> IndexSummary:
    """Index every JPEG and PNG in `folder` and replace the event's files in storage."""
    prefix = event_prefix(event_id)
    start = time.perf_counter()
    summary = IndexSummary()
    vectors: list[np.ndarray] = []
    entries: list[dict[str, Any]] = []
    written: set[str] = set()

    photos = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PHOTO_TYPES)
    for path in photos:
        try:
            image, scale = decode(path, long_edge)
        except pyvips.Error:  # one unreadable file must not stop a whole event
            summary.failed.append(path.name)
            continue
        key = f"{prefix}photos/{path.name}"
        s3.put_object(Bucket=bucket, Key=key, Body=path.read_bytes(), ContentType=PHOTO_TYPES[path.suffix.lower()])
        written.add(key)
        summary.photos += 1

        faces = detector.detect(image)
        summary.photos_without_face += not faces
        for face in faces:
            vectors.append(embedder.embed(align(image, face)))
            x, y, w, h = face.box  # back to the original photo's pixels
            entries.append({"photo": key, "box": [x * scale, y * scale, w * scale, h * scale], "score": face.score})
    summary.faces = len(vectors)

    # An event with no faces gets a (0, 0) matrix; search must treat it as "no matches".
    matrix = np.stack(vectors).astype(np.float16) if vectors else np.zeros((0, 0), np.float16)
    buffer = io.BytesIO()
    np.save(buffer, matrix, allow_pickle=False)
    # ponytail: the two files are written one after the other, so a search running during a re-index
    # can see them out of step. Fine for one writer; M3's queue and Postgres versioning fix it.
    s3.put_object(Bucket=bucket, Key=f"{prefix}faces.npy", Body=buffer.getvalue(), ContentType="application/octet-stream")
    s3.put_object(
        Bucket=bucket,
        Key=f"{prefix}faces.json",
        Body=json.dumps({"model": model, "faces": entries}).encode(),
        ContentType="application/json",
    )
    written |= {f"{prefix}faces.npy", f"{prefix}faces.json"}

    # Remove files from a previous run that are no longer in the folder. Done last, so the
    # event is never left empty if this run fails part way.
    stale = [key for key in list_keys(s3, bucket, prefix) if key not in written]
    for i in range(0, len(stale), 1000):  # delete_objects takes at most 1000 keys
        s3.delete_objects(Bucket=bucket, Delete={"Objects": [{"Key": k} for k in stale[i : i + 1000]], "Quiet": True})

    summary.seconds = time.perf_counter() - start
    return summary


def list_keys(s3: Any, bucket: str, prefix: str) -> list[str]:
    keys, token = [], None
    while True:
        page = s3.list_objects_v2(Bucket=bucket, Prefix=prefix, **({"ContinuationToken": token} if token else {}))
        keys += [obj["Key"] for obj in page.get("Contents", [])]
        if not page.get("IsTruncated"):
            return keys
        token = page["NextContinuationToken"]
