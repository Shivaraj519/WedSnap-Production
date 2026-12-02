import hashlib
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.audit_log import AuditLog
from app.models.photo import Photo
from app.services import photos as photos_service
from app.services.photos import sanitize_filename
from tests.factories import make_image, make_noisy_jpeg
from tests.helpers import auth_headers

URL = "/api/admin/weddings"
FAKE_ID = str(uuid.uuid4())
SAMPLE = {"title": "Royal Wedding 2026", "partner_one": "Vinutha", "partner_two": "Mayuresh"}
HEIC_SAMPLE = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 64


@pytest.fixture
def headers(client, create_admin):
    return auth_headers(client, create_admin)


@pytest.fixture
def wedding(client, headers):
    return client.post(URL, json=SAMPLE, headers=headers).json()


def upload(client, headers, wedding_id, data, filename="IMG_0001.jpg", content_type="image/jpeg"):
    return client.post(
        f"{URL}/{wedding_id}/photos",
        files={"file": (filename, data, content_type)},
        headers=headers,
    )


def photo_rows(engine):
    with Session(engine) as session:
        return list(session.scalars(select(Photo)).all())


def test_upload_requires_auth(client):
    response = client.post(f"{URL}/{FAKE_ID}/photos", files={"file": ("a.jpg", b"x", "image/jpeg")})
    assert response.status_code == 401


def test_upload_stores_original_bytes_and_variants(client, headers, wedding, fake_storage, db_engine):
    data = make_image(color=(10, 20, 30))
    response = upload(client, headers, wedding["id"], data)
    assert response.status_code == 201
    body = response.json()
    assert body["duplicate"] is False
    assert body["sha256"] == hashlib.sha256(data).hexdigest()
    assert (body["width"], body["height"]) == (800, 600)

    paths = sorted(fake_storage.objects)
    assert len(paths) == 3
    assert all(path.startswith(f"{wedding['id']}/") for path in paths)
    original = next(p for p in paths if p.endswith("/original.jpg"))
    assert any(p.endswith("/preview.jpg") for p in paths)
    assert any(p.endswith("/thumb.jpg") for p in paths)
    stored_bytes, stored_type = fake_storage.objects[original]
    assert stored_bytes == data  # byte-for-byte identical to what was uploaded
    assert stored_type == "image/jpeg"

    (photo,) = photo_rows(db_engine)
    assert photo.storage_path == original
    assert photo.status == "ready"
    assert photo.size_bytes == len(data)


def test_user_filename_never_used_in_storage_path(client, headers, wedding, fake_storage):
    response = upload(client, headers, wedding["id"], make_image(), filename="../../evil name.jpg")
    assert response.status_code == 201
    assert response.json()["original_filename"] == "evil name.jpg"
    assert all("evil" not in path for path in fake_storage.objects)


def test_duplicate_upload_is_idempotent(client, headers, wedding, fake_storage, db_engine):
    data = make_image(color=(1, 2, 3))
    first = upload(client, headers, wedding["id"], data)
    second = upload(client, headers, wedding["id"], data)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["id"] == first.json()["id"]
    assert len(fake_storage.objects) == 3
    assert len(photo_rows(db_engine)) == 1


def test_same_image_can_exist_in_different_weddings(client, headers, fake_storage):
    first = client.post(URL, json=SAMPLE, headers=headers).json()
    second = client.post(URL, json={**SAMPLE, "title": "Another Wedding"}, headers=headers).json()
    data = make_image(color=(7, 7, 7))
    one = upload(client, headers, first["id"], data)
    two = upload(client, headers, second["id"], data)
    assert one.status_code == 201 and two.status_code == 201
    assert one.json()["id"] != two.json()["id"]
    assert len(fake_storage.objects) == 6


def test_non_image_is_rejected(client, headers, wedding, fake_storage, db_engine):
    response = upload(client, headers, wedding["id"], b"this is not an image", filename="x.jpg")
    assert response.status_code == 415
    assert fake_storage.objects == {}
    assert photo_rows(db_engine) == []


def test_truncated_jpeg_is_rejected(client, headers, wedding, fake_storage):
    data = make_noisy_jpeg()
    response = upload(client, headers, wedding["id"], data[: len(data) // 2])
    assert response.status_code == 415
    assert fake_storage.objects == {}


def test_heic_is_rejected(client, headers, wedding):
    response = upload(client, headers, wedding["id"], HEIC_SAMPLE, filename="IMG.heic", content_type="image/heic")
    assert response.status_code == 415
    assert "HEIC" in response.json()["detail"]


def test_empty_file_is_rejected(client, headers, wedding):
    assert upload(client, headers, wedding["id"], b"").status_code == 400


def test_oversized_file_is_rejected(client, headers, wedding, monkeypatch, fake_storage):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    response = upload(client, headers, wedding["id"], b"\x00" * (1024 * 1024 + 1))
    assert response.status_code == 413
    assert fake_storage.objects == {}


def test_upload_to_unknown_wedding_returns_404(client, headers):
    assert upload(client, headers, FAKE_ID, make_image()).status_code == 404


def test_storage_failure_returns_502_and_leaves_nothing_behind(client, headers, wedding, fake_storage, db_engine):
    fake_storage.fail_uploads_after = 1  # thumbnail succeeds, preview fails
    response = upload(client, headers, wedding["id"], make_image())
    assert response.status_code == 502
    assert fake_storage.objects == {}
    assert photo_rows(db_engine) == []


def test_retry_after_storage_failure_succeeds(client, headers, wedding, fake_storage, db_engine):
    data = make_image(color=(4, 4, 4))
    fake_storage.fail_uploads_after = 1
    assert upload(client, headers, wedding["id"], data).status_code == 502

    fake_storage.fail_uploads_after = None
    retry = upload(client, headers, wedding["id"], data)
    assert retry.status_code == 201
    assert len(photo_rows(db_engine)) == 1
    assert len(fake_storage.objects) == 3


def test_duplicate_race_is_resolved_cleanly(client, headers, wedding, fake_storage, monkeypatch):
    data = make_image(color=(5, 5, 5))
    first = upload(client, headers, wedding["id"], data)
    assert first.status_code == 201
    stored_before = set(fake_storage.objects)

    # Simulate another request saving the same photo between our check and our insert.
    real_find = photos_service._find_existing
    calls = {"n": 0}

    def flaky_find(db, wedding_id, sha256):
        calls["n"] += 1
        return None if calls["n"] == 1 else real_find(db, wedding_id, sha256)

    monkeypatch.setattr(photos_service, "_find_existing", flaky_find)
    second = upload(client, headers, wedding["id"], data)
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["id"] == first.json()["id"]
    assert set(fake_storage.objects) == stored_before


def test_admin_can_list_photos(client, headers, wedding):
    for color in [(1, 1, 1), (2, 2, 2), (3, 3, 3)]:
        assert upload(client, headers, wedding["id"], make_image(color=color)).status_code == 201
    page = client.get(f"{URL}/{wedding['id']}/photos?limit=2", headers=headers).json()
    assert page["total"] == 3
    assert len(page["items"]) == 2
    assert page["items"][0]["seq"] > page["items"][1]["seq"]
    assert all(item["thumb_url"].startswith("https://fake.storage.test/") for item in page["items"])
    assert "sha256" not in page["items"][0]


def test_admin_can_delete_photo(client, headers, wedding, fake_storage, db_engine):
    uploaded = upload(client, headers, wedding["id"], make_image()).json()
    response = client.delete(f"{URL}/{wedding['id']}/photos/{uploaded['id']}", headers=headers)
    assert response.status_code == 204
    assert fake_storage.objects == {}
    assert photo_rows(db_engine) == []
    with Session(db_engine) as session:
        actions = [row.action for row in session.scalars(select(AuditLog))]
    assert "photo.deleted" in actions


def test_delete_unknown_photo_returns_404(client, headers, wedding):
    assert client.delete(f"{URL}/{wedding['id']}/photos/{FAKE_ID}", headers=headers).status_code == 404


def test_deleting_wedding_removes_stored_photos(client, headers, wedding, fake_storage, db_engine):
    upload(client, headers, wedding["id"], make_image(color=(1, 1, 1)))
    upload(client, headers, wedding["id"], make_image(color=(2, 2, 2)))
    assert len(fake_storage.objects) == 6
    assert client.delete(f"{URL}/{wedding['id']}", headers=headers).status_code == 204
    assert fake_storage.objects == {}
    assert photo_rows(db_engine) == []


def test_wedding_not_deleted_if_storage_cleanup_fails(client, headers, wedding, fake_storage, db_engine):
    upload(client, headers, wedding["id"], make_image())
    fake_storage.fail_delete = True
    assert client.delete(f"{URL}/{wedding['id']}", headers=headers).status_code == 502
    assert client.get(f"{URL}/{wedding['id']}", headers=headers).status_code == 200
    assert len(fake_storage.objects) == 3
    assert len(photo_rows(db_engine)) == 1


@pytest.mark.parametrize(
    "name,expected",
    [
        ("IMG_001.jpg", "IMG_001.jpg"),
        ("C:\\Users\\x\\a.jpg", "a.jpg"),
        ("../../etc/passwd", "passwd"),
        ("   ", "photo.jpg"),
        ("a\x00b.jpg", "ab.jpg"),
        (None, "photo.jpg"),
        ("..", "photo.jpg"),
    ],
)
def test_sanitize_filename(name, expected):
    assert sanitize_filename(name) == expected


def test_sanitize_filename_limits_length():
    result = sanitize_filename("a" * 300 + ".jpg")
    assert len(result) <= 150
    assert result.endswith(".jpg")