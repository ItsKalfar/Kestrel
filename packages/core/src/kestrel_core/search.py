"""Selfie search within one event: exact NumPy search over the event's vectors (SAG-9).

Selfies and their vectors live only in memory here: nothing is written or logged.
"""

import io
import json
import threading
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from botocore.exceptions import ClientError

from kestrel_core.decode import decode
from kestrel_core.events import event_prefix
from kestrel_core.models import SFACE_COSINE_THRESHOLD
from kestrel_core.pipeline import Detector, Embedder, Face


def match_faces(event: np.ndarray, queries: np.ndarray, threshold: float) -> tuple[np.ndarray, np.ndarray]:
    """Rows whose best cosine similarity to any query reaches threshold, best first, with those scores.

    Computes in the event matrix's dtype; pass fp32 for speed (NumPy has no fast fp16 matmul, SAG-9).
    """
    if event.shape[0] == 0:
        return np.empty(0, np.intp), np.empty(0, np.float32)
    scores = (event @ queries.astype(event.dtype).T).max(axis=1)
    rows = np.flatnonzero(scores >= threshold)
    rows = rows[np.argsort(-scores[rows], kind="stable")]
    return rows, scores[rows]


class EventNotFound(LookupError):
    pass


class NoFaceFound(ValueError):
    pass


@dataclass(frozen=True)
class Match:
    photo: str  # storage key of the photo
    score: float  # best cosine similarity between a selfie and a face in the photo


@dataclass(frozen=True)
class _Event:
    vectors: np.ndarray  # fp16, one row per face
    photos: np.ndarray  # storage key of each row's photo


class EventSearch:
    """Searches events stored by `index_event`, keeping recently used events in memory."""

    def __init__(
        self,
        s3: Any,  # a boto3 S3 client, or anything with get_object
        bucket: str,
        detector: Detector,
        embedder: Embedder,
        align: Callable[[np.ndarray, Face], np.ndarray],
        model: str,
        threshold: float = SFACE_COSINE_THRESHOLD,
        cache_bytes: int = 1 << 30,
        long_edge: int = 640,
    ):
        self.s3, self.bucket, self.model = s3, bucket, model
        self.detector, self.embedder, self.align = detector, embedder, align
        self.threshold, self.cache_bytes, self.long_edge = threshold, cache_bytes, long_edge
        self._cache: OrderedDict[str, _Event] = OrderedDict()
        self._cached_bytes = 0
        self._lock = threading.Lock()  # the API serves requests from several threads

    def search(self, event_id: str, selfies: Sequence[bytes | str | Path]) -> list[Match]:
        """Photos in the event that show the person in the selfies, best first, each photo once.

        Raises EventNotFound for an unknown event and NoFaceFound if no selfie has a face.
        """
        event = self._event(event_id)
        queries = [v for v in (self._selfie_vector(s) for s in selfies) if v is not None]
        if not queries:
            raise NoFaceFound("no face found in the selfie")
        rows, scores = match_faces(event.vectors.astype(np.float32), np.stack(queries), self.threshold)
        best: dict[str, float] = {}
        for photo, score in zip(event.photos[rows], scores, strict=True):
            best.setdefault(str(photo), float(score))  # rows are best first, so the first score is the photo's best
        return [Match(photo, score) for photo, score in best.items()]

    def _selfie_vector(self, selfie: bytes | str | Path) -> np.ndarray | None:
        image, _ = decode(selfie, self.long_edge)
        faces = self.detector.detect(image)
        if not faces:
            return None
        largest = max(faces, key=lambda f: f.box[2] * f.box[3])
        return self.embedder.embed(self.align(image, largest))

    def _event(self, event_id: str) -> _Event:
        prefix = event_prefix(event_id)
        with self._lock:
            if (cached := self._cache.get(event_id)) is not None:
                self._cache.move_to_end(event_id)
                return cached
            # ponytail: one lock covers loading too, so a cold load (one R2 download) briefly
            # blocks other searches. Per-event locks if that shows up in latency.
            event = self._load(prefix)
            self._cache[event_id] = event
            self._cached_bytes += event.vectors.nbytes
            while self._cached_bytes > self.cache_bytes and len(self._cache) > 1:  # keep at least the newest
                _, dropped = self._cache.popitem(last=False)
                self._cached_bytes -= dropped.vectors.nbytes
            return event

    def _load(self, prefix: str) -> _Event:
        # ponytail: a cached event is not refreshed after a re-index. Restart, or add an ETag check in M3.
        try:
            meta = json.loads(self._get(f"{prefix}faces.json"))
            vectors = np.load(io.BytesIO(self._get(f"{prefix}faces.npy")), allow_pickle=False)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                raise EventNotFound(f"no indexed event at {prefix}") from None
            raise
        if meta["model"] != self.model:
            raise ValueError(f"event was indexed with {meta['model']}, not {self.model}; index it again")
        if len(meta["faces"]) != vectors.shape[0]:
            raise ValueError(f"{prefix}faces.json and faces.npy disagree; index the event again")
        return _Event(vectors, np.array([f["photo"] for f in meta["faces"]], dtype=object))

    def _get(self, key: str) -> bytes:
        return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
