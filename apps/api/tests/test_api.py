import os

import pytest
import pyvips
from fastapi.testclient import TestClient
from kestrel_api.main import MAX_REQUEST_BYTES, MAX_SELFIE_BYTES, app, get_searcher
from kestrel_core.search import EventNotFound, Match, NoFaceFound


class FakeSearcher:
    def __init__(self):
        self.received: list[bytes] = []

    def search(self, event_id, selfies):
        self.received = selfies
        if event_id == "missing":
            raise EventNotFound(event_id)
        if selfies[0] == b"no face":
            raise NoFaceFound("no face")
        if selfies[0] == b"not an image":
            raise pyvips.Error("unreadable")
        return [Match(f"events/{event_id}/photos/b.jpg", 0.91234), Match(f"events/{event_id}/photos/a.jpg", 0.5)]

    def photo_url(self, key):
        return f"https://storage.example/{key}?signed"


@pytest.fixture
def client():
    fake = FakeSearcher()
    app.dependency_overrides[get_searcher] = lambda: fake
    yield TestClient(app), fake  # no `with`, so the real models and storage are never loaded
    app.dependency_overrides.clear()


def post(client, event, *selfies, field="selfies"):
    return client.post(f"/events/{event}/search", files=[(field, (f"{i}.jpg", s, "image/jpeg")) for i, s in enumerate(selfies)])


def test_returns_matches_best_first_with_urls(client):
    http, fake = client
    selfie = os.urandom(2 * 1024 * 1024)  # bigger than Starlette's 1 MB spool limit
    response = post(http, "wedding-1", selfie, b"second")
    assert response.status_code == 200
    assert response.json() == {
        "matches": [
            {"photo": "b.jpg", "score": 0.9123, "url": "https://storage.example/events/wedding-1/photos/b.jpg?signed"},
            {"photo": "a.jpg", "score": 0.5, "url": "https://storage.example/events/wedding-1/photos/a.jpg?signed"},
        ]
    }
    assert fake.received == [selfie, b"second"]  # bytes arrive unchanged


def test_unknown_event(client):
    assert post(client[0], "missing", b"x").status_code == 404


def test_no_face(client):
    response = post(client[0], "wedding-1", b"no face")
    assert response.status_code == 422
    assert response.json()["detail"] == "no face found in the selfie"


def test_not_an_image(client):
    assert post(client[0], "wedding-1", b"not an image").status_code == 422


def test_selfie_too_large(client):
    assert post(client[0], "wedding-1", b"x" * (MAX_SELFIE_BYTES + 1)).status_code == 413


def test_request_too_large(client):
    response = client[0].post(
        "/events/wedding-1/search",
        content=b"x" * (MAX_REQUEST_BYTES + 1),
        headers={"content-type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 413


def test_too_many_selfies(client):
    assert post(client[0], "wedding-1", b"1", b"2", b"3", b"4").status_code == 422


@pytest.mark.parametrize("field", ["photo", "selfie"])
def test_missing_selfies_field(client, field):
    assert post(client[0], "wedding-1", b"x", field=field).status_code == 422


def test_not_multipart(client):
    response = client[0].post("/events/wedding-1/search", content=b"x", headers={"content-type": "image/jpeg"})
    assert response.status_code == 422


def test_bad_event_id(client):
    assert post(client[0], "bad.id", b"x").status_code == 422


def test_cors_allows_only_the_demo_page(client):
    preflight = {"access-control-request-method": "POST"}
    ok = client[0].options("/events/e/search", headers={"origin": "http://localhost:3000", **preflight})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    other = client[0].options("/events/e/search", headers={"origin": "https://evil.example", **preflight})
    assert "access-control-allow-origin" not in other.headers


def test_health(client):
    assert client[0].get("/health").json() == {"status": "ok"}
