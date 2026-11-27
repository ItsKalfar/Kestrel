import os
from pathlib import Path

import cv2
import numpy as np
import pytest
from kestrel_core.decode import decode
from kestrel_core.models import (
    SFACE_TEMPLATE,
    SFace,
    YuNet,
    align,
    similarity_transform,
)
from kestrel_core.pipeline import Detector, Embedder, Face

MODELS = Path(__file__).parents[3] / "models"
YUNET = MODELS / "face_detection_yunet_2026may.onnx"
SFACE = MODELS / "face_recognition_sface_2021dec.onnx"
needs_weights = pytest.mark.skipif(
    not (YUNET.exists() and SFACE.exists()), reason="weights missing: run `uv run python models/download.py`"
)


@pytest.fixture(scope="module")
def yunet() -> YuNet:
    return YuNet(YUNET)


@pytest.fixture(scope="module")
def sface() -> SFace:
    return SFace(SFACE)


def template_face() -> Face:
    points = tuple((float(x), float(y)) for x, y in SFACE_TEMPLATE)
    return Face(box=(0, 0, 112, 112), landmarks=points, score=1.0)  # pyright: ignore[reportArgumentType]


def test_similarity_transform_recovers_known_transform():
    angle, scale, shift = 0.3, 1.7, np.array([5.0, -2.0])
    rotation = scale * np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    dst = SFACE_TEMPLATE @ rotation.T + shift
    matrix = similarity_transform(SFACE_TEMPLATE, dst)
    np.testing.assert_allclose(matrix, np.hstack([rotation, shift[:, None]]), atol=1e-9)


def test_align_keeps_a_face_already_in_template_position():
    image = np.random.default_rng(0).integers(0, 256, (200, 200, 3), dtype=np.uint8)
    aligned = align(image, template_face())
    assert aligned.shape == (112, 112, 3) and aligned.dtype == np.uint8
    np.testing.assert_array_equal(aligned, image[:112, :112])


@needs_weights
@pytest.mark.parametrize("shape", [(240, 320), (100, 150), (481, 33)])
def test_blank_image_has_no_faces(yunet: YuNet, shape):
    assert yunet.detect(np.zeros((*shape, 3), np.uint8)) == []
    assert yunet.detect(np.full((*shape, 3), 255, np.uint8)) == []


@needs_weights
def test_embedding_is_unit_length_128d(sface: SFace):
    face = np.random.default_rng(1).integers(0, 256, (112, 112, 3), dtype=np.uint8)
    vector = sface.embed(face)
    assert vector.shape == (128,) and vector.dtype == np.float32
    assert np.linalg.norm(vector) == pytest.approx(1.0, abs=1e-5)


@needs_weights
def test_models_satisfy_the_interfaces(yunet: YuNet, sface: SFace):
    detector: Detector = yunet
    embedder: Embedder = sface
    assert detector and embedder


# Opt-in: KESTREL_TEST_PHOTO=/path/to/your/photo.jpg uv run pytest -k real_photo
# Checks a real face is found, and that our ONNX Runtime code matches OpenCV's own
# YuNet and SFace implementations. Prints nothing about the face.
PHOTO = os.environ.get("KESTREL_TEST_PHOTO")


@needs_weights
@pytest.mark.skipif(not PHOTO, reason="set KESTREL_TEST_PHOTO to a local photo with a face")
def test_real_photo_matches_opencv(yunet: YuNet, sface: SFace):
    image, _ = decode(str(PHOTO), 640)
    faces = yunet.detect(image)
    assert faces, "no face found"

    bgr = np.ascontiguousarray(image[:, :, ::-1])
    reference = cv2.FaceDetectorYN.create(str(YUNET), "", (bgr.shape[1], bgr.shape[0]), 0.6, 0.3, 5000)
    _, ref = reference.detect(bgr)
    assert ref is not None and len(ref) == len(faces)

    best = max(faces, key=lambda f: f.score)
    ref_best = ref[np.argmax(ref[:, 14])]
    np.testing.assert_allclose(best.box, ref_best[:4], atol=1.0)
    np.testing.assert_allclose(np.array(best.landmarks).ravel(), ref_best[4:14], atol=1.0)

    ours = sface.embed(align(image, best))
    recognizer = cv2.FaceRecognizerSF.create(str(SFACE), "")
    theirs = recognizer.feature(recognizer.alignCrop(bgr, ref_best)).ravel()
    assert float(ours @ (theirs / np.linalg.norm(theirs))) > 0.99
