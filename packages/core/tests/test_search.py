import io
import json

import numpy as np
import pytest
import pyvips
from botocore.exceptions import ClientError
from kestrel_core.pipeline import Face
from kestrel_core.search import EventNotFound, EventSearch, NoFaceFound, match_faces

DIM = 128


def unit(rng, n):
    x = rng.standard_normal((n, DIM)).astype(np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


class FakeS3:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.gets = 0

    def get_object(self, Bucket, Key):
        self.gets += 1
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": io.BytesIO(self.objects[Key])}

    def add_event(self, event_id, vectors, photos, model="fake"):
        buffer = io.BytesIO()
        np.save(buffer, vectors.astype(np.float16), allow_pickle=False)
        self.objects[f"events/{event_id}/faces.npy"] = buffer.getvalue()
        faces = [{"photo": p, "box": [0, 0, 1, 1], "score": 1.0} for p in photos]
        self.objects[f"events/{event_id}/faces.json"] = json.dumps({"model": model, "faces": faces}).encode()


class FakeModels:
    """Detector, aligner and embedder in one. Each selfie image's width picks the vector it maps to.

    A selfie of width 0–99 px has no face. Otherwise it has two faces; the larger one's
    vector is `vectors[width // 100]` and the smaller one's is a decoy that matches nothing.
    """

    def __init__(self, vectors):
        self.vectors = vectors

    def detect(self, image):
        index = image.shape[1] // 100
        if index == 0:
            return []
        small = Face(box=(0, 0, 5, 5), landmarks=((0.0, 0.0),) * 5, score=0.9)  # pyright: ignore[reportArgumentType]
        large = Face(box=(0, 0, 50, 50), landmarks=((float(index), 0.0),) * 5, score=0.8)  # pyright: ignore[reportArgumentType]
        return [small, large]

    def align(self, image, face):
        return np.array([face.landmarks[0][0]])  # the vector index, or 0 for the decoy

    def embed(self, face):
        index = int(face[0])
        return self.vectors[index] if index else -self.vectors[1]


def selfie(width):
    return (pyvips.Image.black(width, 20, bands=3) + 128).cast("uchar").write_to_buffer(".png")


@pytest.fixture
def setup():
    rng = np.random.default_rng(0)
    vectors = unit(rng, 500)
    photos = [f"events/e1/photos/{i // 2}.jpg" for i in range(500)]  # two faces per photo
    s3 = FakeS3()
    s3.add_event("e1", vectors, photos)
    models = FakeModels(vectors)
    search = EventSearch(s3, "bucket", models, models, models.align, "fake")
    return search, s3, vectors


def test_planted_face_is_found_first(setup):
    search, _, _ = setup
    matches = search.search("e1", [selfie(300)])  # largest face maps to row 3 -> photo 1.jpg
    assert matches[0].photo == "events/e1/photos/1.jpg"
    assert matches[0].score == pytest.approx(1.0, abs=1e-3)
    assert len(matches) < 5  # random 128-d unit vectors rarely pass 0.363


def test_faces_in_the_same_photo_are_merged(setup):
    search, _, _ = setup
    matches = search.search("e1", [selfie(200), selfie(300)])  # rows 2 and 3 are both in photo 1.jpg
    assert [m.photo for m in matches].count("events/e1/photos/1.jpg") == 1
    assert matches[0].photo == "events/e1/photos/1.jpg"


def test_several_selfies_and_one_without_a_face(setup):
    search, _, _ = setup
    matches = search.search("e1", [selfie(50), selfie(500)])  # first has no face; row 5 -> photo 2.jpg
    assert matches[0].photo == "events/e1/photos/2.jpg"


def test_no_face_in_any_selfie(setup):
    search, _, _ = setup
    with pytest.raises(NoFaceFound):
        search.search("e1", [selfie(50)])


def test_unknown_event(setup):
    search, _, _ = setup
    with pytest.raises(EventNotFound):
        search.search("missing", [selfie(300)])


def test_event_from_another_model_is_refused(setup):
    search, s3, vectors = setup
    s3.add_event("old", vectors, ["p"] * 500, model="other")
    with pytest.raises(ValueError, match="index it again"):
        search.search("old", [selfie(300)])


def test_event_with_no_faces_gives_no_matches(setup):
    search, s3, _ = setup
    s3.add_event("empty", np.zeros((0, 0)), [])
    assert search.search("empty", [selfie(300)]) == []


def test_threshold_is_respected(setup):
    _, s3, vectors = setup
    models = FakeModels(vectors)
    strict = EventSearch(s3, "bucket", models, models, models.align, "fake", threshold=1.01)
    assert strict.search("e1", [selfie(300)]) == []


def test_cache_keeps_recent_events_within_the_limit(setup):
    _, s3, vectors = setup
    for name in ("a", "b", "c"):
        s3.add_event(name, vectors, ["p"] * 500)
    models = FakeModels(vectors)
    one_event = 500 * DIM * 2  # fp16 bytes
    search = EventSearch(s3, "bucket", models, models, models.align, "fake", cache_bytes=2 * one_event)

    for name in ("a", "b", "a", "c"):  # c pushes out b, the least recently used
        search.search(name, [selfie(300)])
    assert list(search._cache) == ["a", "c"]
    assert search._cached_bytes == 2 * one_event

    gets = s3.gets
    search.search("a", [selfie(300)])
    assert s3.gets == gets  # still cached
    search.search("b", [selfie(300)])
    assert s3.gets == gets + 2  # reloaded both files


def test_match_faces_orders_by_score():
    event = np.array([[1, 0], [0.6, 0.8], [0, 1]], np.float32)
    rows, scores = match_faces(event, np.array([[0, 1]], np.float32), threshold=0.5)
    assert rows.tolist() == [2, 1]
    np.testing.assert_allclose(scores, [1.0, 0.8])
