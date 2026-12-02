import json

import httpx
import pytest

from app.core.config import get_settings
from app.services import storage
from app.services.storage import StorageError, SupabaseStorage

BASE = "https://test-project.supabase.co/storage/v1"


class Recorder:
    def __init__(self):
        self.requests = []
        self.handler = lambda request: httpx.Response(200, json={})


@pytest.fixture
def recorder(monkeypatch):
    rec = Recorder()

    def new_client():
        def handler(request):
            rec.requests.append(request)
            return rec.handler(request)

        return httpx.Client(transport=httpx.MockTransport(handler))

    monkeypatch.setattr(storage, "_new_client", new_client)
    monkeypatch.setattr(storage.time, "sleep", lambda seconds: None)
    return rec


def test_upload_request_shape(recorder):
    SupabaseStorage().upload("w1/p1/original.jpg", b"bytes", "image/jpeg")
    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == f"{BASE}/object/wedding-photos/w1/p1/original.jpg"
    assert request.content == b"bytes"
    assert request.headers["content-type"] == "image/jpeg"
    assert request.headers["x-upsert"] == "false"
    assert request.headers["apikey"] == "test-secret-key"
    assert request.headers["authorization"] == "Bearer test-secret-key"


def test_upload_client_error_is_not_retried(recorder):
    recorder.handler = lambda request: httpx.Response(400, json={"message": "bad"})
    with pytest.raises(StorageError):
        SupabaseStorage().upload("a/b.jpg", b"x", "image/jpeg")
    assert len(recorder.requests) == 1


def test_upload_retries_server_errors_then_succeeds(recorder):
    answers = [503, 503, 200]
    recorder.handler = lambda request: httpx.Response(answers[len(recorder.requests) - 1], json={})
    SupabaseStorage().upload("a/b.jpg", b"x", "image/jpeg")
    assert len(recorder.requests) == 3


def test_upload_gives_up_after_three_failed_attempts(recorder):
    recorder.handler = lambda request: httpx.Response(500, json={})
    with pytest.raises(StorageError):
        SupabaseStorage().upload("a/b.jpg", b"x", "image/jpeg")
    assert len(recorder.requests) == 3


def test_upload_retries_network_errors(recorder):
    def boom(request):
        raise httpx.ConnectError("connection lost", request=request)

    recorder.handler = boom
    with pytest.raises(StorageError):
        SupabaseStorage().upload("a/b.jpg", b"x", "image/jpeg")
    assert len(recorder.requests) == 3


def test_sign_builds_urls_and_skips_failed_paths(recorder):
    def handler(request):
        assert json.loads(request.content) == {"expiresIn": 600, "paths": ["a/b.jpg", "c/d.jpg"]}
        return httpx.Response(
            200,
            json=[
                {"path": "a/b.jpg", "signedURL": "/object/sign/wedding-photos/a/b.jpg?token=T1", "error": None},
                {"path": "c/d.jpg", "signedURL": None, "error": "Object not found"},
            ],
        )

    recorder.handler = handler
    urls = SupabaseStorage().sign(["a/b.jpg", "c/d.jpg"], 600, download_name="My Photo.jpg")
    assert urls == {
        "a/b.jpg": f"{BASE}/object/sign/wedding-photos/a/b.jpg?token=T1&download=My%20Photo.jpg"
    }


def test_sign_with_no_paths_makes_no_request(recorder):
    assert SupabaseStorage().sign([], 600) == {}
    assert recorder.requests == []


def test_sign_splits_large_requests(recorder):
    def handler(request):
        paths = json.loads(request.content)["paths"]
        return httpx.Response(
            200,
            json=[{"path": p, "signedURL": f"/object/sign/wedding-photos/{p}?token=t", "error": None} for p in paths],
        )

    recorder.handler = handler
    urls = SupabaseStorage().sign([f"p{i}.jpg" for i in range(150)], 60)
    assert len(recorder.requests) == 2
    assert len(urls) == 150


def test_delete_splits_large_requests(recorder):
    recorder.handler = lambda request: httpx.Response(200, json=[])
    SupabaseStorage().delete([f"p{i}.jpg" for i in range(250)])
    assert len(recorder.requests) == 3
    assert all(request.method == "DELETE" for request in recorder.requests)
    assert json.loads(recorder.requests[0].content)["prefixes"][0] == "p0.jpg"


def test_delete_rejection_raises(recorder):
    recorder.handler = lambda request: httpx.Response(403, json={})
    with pytest.raises(StorageError):
        SupabaseStorage().delete(["a/b.jpg"])
    assert len(recorder.requests) == 1


def test_new_style_secret_key_is_sent_only_as_apikey(recorder, monkeypatch):
    monkeypatch.setattr(get_settings(), "supabase_secret_key", "sb_secret_abc")
    SupabaseStorage().upload("a/b.jpg", b"x", "image/jpeg")
    headers = recorder.requests[0].headers
    assert headers["apikey"] == "sb_secret_abc"
    assert "authorization" not in headers


def test_paths_are_url_quoted(recorder):
    SupabaseStorage().upload("w 1/p#.jpg", b"x", "image/jpeg")
    assert str(recorder.requests[0].url).endswith("/object/wedding-photos/w%201/p%23.jpg")