import uuid

import pytest

from app.core.config import get_settings
from tests.factories import make_image
from tests.helpers import auth_headers

URL = "/api/admin/weddings"
SAMPLE = {"title": "Royal Wedding 2026", "partner_one": "Vinutha", "partner_two": "Mayuresh"}


@pytest.fixture
def headers(client, create_admin):
    return auth_headers(client, create_admin)


@pytest.fixture
def wedding(client, headers):
    return client.post(URL, json=SAMPLE, headers=headers).json()


def put_cover(client, headers, wedding_id, data, filename="cover.jpg"):
    return client.post(
        f"{URL}/{wedding_id}/cover", files={"file": (filename, data, "image/jpeg")}, headers=headers
    )


def cover_paths(fake_storage):
    return sorted(p for p in fake_storage.objects if "/cover/" in p)


def test_cover_requires_auth(client, wedding):
    response = client.post(f"{URL}/{wedding['id']}/cover", files={"file": ("a.jpg", b"x", "image/jpeg")})
    assert response.status_code == 401
    assert client.delete(f"{URL}/{wedding['id']}/cover").status_code == 401


def test_cover_upload_is_stored_and_shown_to_guests(client, headers, wedding, fake_storage):
    response = put_cover(client, headers, wedding["id"], make_image(size=(3000, 2000)))
    assert response.status_code == 200
    body = response.json()
    assert body["has_cover"] is True
    assert body["cover_image_url"].startswith("https://fake.storage.test/")

    (path,) = cover_paths(fake_storage)
    assert path.startswith(f"{wedding['id']}/cover/") and path.endswith(".jpg")
    assert client.get(f"{URL}/{wedding['id']}", headers=headers).json()["has_cover"] is True

    public = client.get(f"/api/public/weddings/{wedding['slug']}").json()
    assert public["cover_image_url"].startswith("https://fake.storage.test/")
    assert "/cover/" in public["cover_image_url"]


def test_cover_is_resized_to_cover_size(client, headers, wedding, fake_storage):
    import io

    from PIL import Image

    put_cover(client, headers, wedding["id"], make_image(size=(4000, 3000)))
    (path,) = cover_paths(fake_storage)
    assert Image.open(io.BytesIO(fake_storage.objects[path][0])).size == (2400, 1800)


def test_replacing_cover_removes_the_old_file(client, headers, wedding, fake_storage):
    put_cover(client, headers, wedding["id"], make_image(color=(1, 1, 1)))
    (old_path,) = cover_paths(fake_storage)
    put_cover(client, headers, wedding["id"], make_image(color=(2, 2, 2)))
    (new_path,) = cover_paths(fake_storage)
    assert new_path != old_path
    assert old_path in fake_storage.deleted


def test_deleting_cover_clears_it(client, headers, wedding, fake_storage):
    put_cover(client, headers, wedding["id"], make_image())
    assert client.delete(f"{URL}/{wedding['id']}/cover", headers=headers).status_code == 204
    assert cover_paths(fake_storage) == []
    assert client.get(f"{URL}/{wedding['id']}", headers=headers).json()["has_cover"] is False
    assert client.get(f"/api/public/weddings/{wedding['slug']}").json()["cover_image_url"] is None
    # deleting again is harmless
    assert client.delete(f"{URL}/{wedding['id']}/cover", headers=headers).status_code == 204


def test_invalid_cover_is_rejected(client, headers, wedding, fake_storage):
    assert put_cover(client, headers, wedding["id"], b"not an image").status_code == 415
    assert put_cover(client, headers, wedding["id"], b"").status_code == 400
    assert fake_storage.objects == {}


def test_oversized_cover_is_rejected(client, headers, wedding, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    assert put_cover(client, headers, wedding["id"], b"\x00" * (1024 * 1024 + 1)).status_code == 413


def test_cover_storage_failure_changes_nothing(client, headers, wedding, fake_storage):
    fake_storage.fail_uploads_after = 0
    assert put_cover(client, headers, wedding["id"], make_image()).status_code == 502
    assert client.get(f"{URL}/{wedding['id']}", headers=headers).json()["has_cover"] is False


def test_cover_for_unknown_wedding_returns_404(client, headers):
    assert put_cover(client, headers, str(uuid.uuid4()), make_image()).status_code == 404


def test_public_wedding_survives_cover_signing_failure(client, headers, wedding, fake_storage):
    put_cover(client, headers, wedding["id"], make_image())
    fake_storage.fail_signing = True
    response = client.get(f"/api/public/weddings/{wedding['slug']}")
    assert response.status_code == 200
    assert response.json()["cover_image_url"] is None


def test_deleting_wedding_removes_cover_file(client, headers, wedding, fake_storage):
    put_cover(client, headers, wedding["id"], make_image())
    assert client.delete(f"{URL}/{wedding['id']}", headers=headers).status_code == 204
    assert fake_storage.objects == {}