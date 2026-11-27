"""Face pipeline data types and model interfaces.

Models plug in behind these Protocols, so the model choice (SAG-7, SAG-10) can change
without touching the code that uses them.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

type Point = tuple[float, float]


@dataclass(frozen=True)
class Face:
    """One detected face, in the pixel coordinates of the image given to the detector."""

    box: tuple[float, float, float, float]  # x, y, width, height
    landmarks: tuple[Point, Point, Point, Point, Point]  # right eye, left eye, nose, right mouth, left mouth
    score: float


class Detector(Protocol):
    def detect(self, image: np.ndarray) -> list[Face]:
        """Find faces in an RGB uint8 image of shape (height, width, 3)."""
        ...


class Embedder(Protocol):
    def embed(self, face: np.ndarray) -> np.ndarray:
        """Turn an aligned RGB face crop into a unit-length float32 vector."""
        ...
