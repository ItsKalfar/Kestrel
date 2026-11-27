import io
import json

import numpy as np
import pytest
import pyvips
from kestrel_core.events import event_prefix, index_event
from kestrel_core.pipeline import Face


class FakeS3:
    """In-memory stand-in for the three boto3 calls index_event uses."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[Key] = Body

    def list_objects_v2(self, Bucket, Prefix, ContinuationToken=None):
        keys = sorted(k for k in self.objects if k.startswith(Prefix))
        page = int(ContinuationToken or 0)
        chunk = keys[page * 2 : page * 2 + 2]  # tiny pages, so pagination is exercised
        more = len(keys) > page * 2 + 2
        return {"Contents": [{"Key": k} for k in chunk], "IsTruncated": more, "NextContinuationToken": str(page + 1)}

    def delete_objects(self, Bucket, Delete):
        for obj in Delete["Objects"]:
            del self.objects[obj["Key"]]


class FakeDetector:
    """Finds one face per 100 px of image width, so each photo's face count is known."""

    def detect(self, image):
        return [Face(box=(i * 10.0, 5.0, 8.0, 8.0), landmarks=((0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)), score=0.9) for i in range(image.shape[1] // 100)]


class FakeEmbedder:
    """Encodes the aligned crop's mean brightness, so a vector can be traced back to its photo."""

    def embed(self, face):
        vector = np.zeros(4, np.float32)
        vector[0] = face.mean() / 255
        return vector


def fake_align(image, face):
    return image


def write_photo(folder, name, width, brightness):
    (pyvips.Image.black(width, 50, bands=3) + brightness).cast("uchar").write_to_file(str(folder / name))


def run(folder, s3, **kwargs):
    return index_event("wedding-1", folder, s3, "bucket", FakeDetector(), FakeEmbedder(), fake_align, "fake", **kwargs)


def load(s3):
    matrix = np.load(io.BytesIO(s3.objects["events/wedding-1/faces.npy"]), allow_pickle=False)
    return matrix, json.loads(s3.objects["events/wedding-1/faces.json"])


def test_layout_and_row_order(tmp_path):
    write_photo(tmp_path, "b.png", 200, 200)  # 2 faces
    write_photo(tmp_path, "a.jpg", 100, 50)  # 1 face; sorted first
    write_photo(tmp_path, "c.jpg", 50, 120)  # no face
    (tmp_path / "notes.txt").write_text("not a photo")
    s3 = FakeS3()

    summary = run(tmp_path, s3)

    assert (summary.photos, summary.faces, summary.photos_without_face, summary.failed) == (3, 3, 1, [])
    assert sorted(s3.objects) == [
        "events/wedding-1/faces.json",
        "events/wedding-1/faces.npy",
        "events/wedding-1/photos/a.jpg",
        "events/wedding-1/photos/b.png",
        "events/wedding-1/photos/c.jpg",
    ]
    matrix, meta = load(s3)
    assert matrix.dtype == np.float16 and matrix.shape == (3, 4)
    assert meta["model"] == "fake"
    photos = [f["photo"].rsplit("/", 1)[1] for f in meta["faces"]]
    assert photos == ["a.jpg", "b.png", "b.png"]
    # Row N's vector came from entry N's photo (brightness 50 for a.jpg, 200 for b.png; JPEG is lossy).
    np.testing.assert_allclose(matrix[:, 0], [50 / 255, 200 / 255, 200 / 255], atol=0.02)
    assert s3.objects["events/wedding-1/photos/a.jpg"] == (tmp_path / "a.jpg").read_bytes()


def test_boxes_are_in_original_pixels(tmp_path):
    write_photo(tmp_path, "big.png", 400, 10)  # shrunk to 200 px wide, so scale is 2
    s3 = FakeS3()
    run(tmp_path, s3, long_edge=200)
    _, meta = load(s3)
    assert [f["box"] for f in meta["faces"]] == [[0.0, 10.0, 16.0, 16.0], [20.0, 10.0, 16.0, 16.0]]


def test_rerun_replaces_the_event(tmp_path):
    write_photo(tmp_path, "a.png", 100, 10)
    write_photo(tmp_path, "b.png", 100, 20)
    s3 = FakeS3()
    s3.objects["events/other/faces.npy"] = b"another event"
    run(tmp_path, s3)

    (tmp_path / "b.png").unlink()
    run(tmp_path, s3)

    assert sorted(s3.objects) == [
        "events/other/faces.npy",
        "events/wedding-1/faces.json",
        "events/wedding-1/faces.npy",
        "events/wedding-1/photos/a.png",
    ]
    matrix, meta = load(s3)
    assert matrix.shape[0] == len(meta["faces"]) == 1


def test_unreadable_photo_is_skipped_and_reported(tmp_path):
    write_photo(tmp_path, "good.png", 100, 10)
    (tmp_path / "broken.jpg").write_bytes(b"not really a jpeg")
    s3 = FakeS3()
    summary = run(tmp_path, s3)
    assert summary.failed == ["broken.jpg"]
    assert summary.photos == 1
    assert "events/wedding-1/photos/broken.jpg" not in s3.objects


def test_event_with_no_faces(tmp_path):
    write_photo(tmp_path, "empty.png", 50, 10)
    s3 = FakeS3()
    summary = run(tmp_path, s3)
    matrix, meta = load(s3)
    assert summary.faces == 0 and matrix.shape[0] == 0 and meta["faces"] == []


@pytest.mark.parametrize("bad", ["", "../x", "a/b", "with space", "x" * 65])
def test_event_id_is_restricted(bad):
    with pytest.raises(ValueError):
        event_prefix(bad)
