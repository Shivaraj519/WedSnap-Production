import hashlib
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes import device_api
from app.core.config import get_settings
from app.core.rate_limit import device_upload_limiter
from app.models.photo import Photo
from app.models.upload_job import UploadJob
from tests.factories import make_image, make_noisy_jpeg
from tests.helpers import auth_headers

URL = "/api/admin/weddings"
SAMPLE = {"title": "Royal Wedding 2026", "partner_one": "Vinutha", "partner_two": "Mayuresh"}


@pytest.fixture
def headers(client, create_admin):
    return auth_headers(client, create_admin)


@pytest.fixture
def wedding(client, headers):
    return client.post(URL, json=SAMPLE, headers=headers).json()


@pytest.fixture
def device(client, headers, wedding):
    body = {"name": "Photographer phone", "device_type": "android"}
    return client.post(f"{URL}/{wedding['id']}/devices", json=body, headers=headers).json()


@pytest.fixture
def device_headers(device):
    return {"X-Device-Token": device["token"]}


def send(client, device_headers, data, job_id="job-0001", filename="IMG_0001.jpg"):
    return client.post(
        "/api/device/photos",
        files={"file": (filename, data, "image/jpeg")},
        headers={**device_headers, "X-Client-Job-Id": job_id},
    )


def jobs(engine):
    with Session(engine) as session:
        return list(session.scalars(select(UploadJob).order_by(UploadJob.created_at, UploadJob.id)).all())


def photos(engine):
    with Session(engine) as session:
        return list(session.scalars(select(Photo)).all())


def test_upload_requires_a_device_token(client):
    response = client.post(
        "/api/device/photos",
        files={"file": ("a.jpg", b"x", "image/jpeg")},
        headers={"X-Client-Job-Id": "job-1"},
    )
    assert response.status_code == 401


def test_upload_requires_a_valid_job_id(client, device_headers):
    files = {"file": ("a.jpg", make_image(), "image/jpeg")}
    assert client.post("/api/device/photos", files=files, headers=device_headers).status_code == 422
    for bad in ("has space", "semi;colon", "x" * 101):
        files = {"file": ("a.jpg", make_image(), "image/jpeg")}
        response = client.post("/api/device/photos", files=files, headers={**device_headers, "X-Client-Job-Id": bad})
        assert response.status_code == 422


def test_upload_stores_photo_and_records_the_job(client, device, device_headers, fake_storage, db_engine):
    data = make_image(color=(10, 20, 30))
    response = send(client, device_headers, data)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "completed" and body["duplicate"] is False
    assert body["sha256"] == hashlib.sha256(data).hexdigest()

    (photo,) = photos(db_engine)
    assert str(photo.device_id) == device["id"]
    original = next(p for p in fake_storage.objects if p.endswith("/original.jpg"))
    assert fake_storage.objects[original][0] == data
    assert len(fake_storage.objects) == 3

    (job,) = jobs(db_engine)
    assert job.status == "completed" and job.attempts == 1
    assert job.client_job_id == "job-0001" and job.photo_id == photo.id
    assert job.sha256 == photo.sha256 and job.completed_at is not None


def test_repeating_a_finished_job_changes_nothing(client, device_headers, fake_storage, db_engine):
    data = make_image(color=(10, 20, 30))
    first = send(client, device_headers, data)
    stored = set(fake_storage.objects)
    again = send(client, device_headers, data)
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["photo_id"] == first.json()["photo_id"]
    assert set(fake_storage.objects) == stored
    assert len(photos(db_engine)) == 1
    assert jobs(db_engine)[0].attempts == 1


def test_same_photo_under_a_new_job_is_a_duplicate(client, device_headers, db_engine):
    data = make_image(color=(40, 40, 40))
    first = send(client, device_headers, data, job_id="job-a")
    second = send(client, device_headers, data, job_id="job-b")
    assert second.status_code == 200
    assert second.json()["status"] == "duplicate" and second.json()["duplicate"] is True
    assert second.json()["photo_id"] == first.json()["photo_id"]
    assert {j.client_job_id: j.status for j in jobs(db_engine)} == {"job-a": "completed", "job-b": "duplicate"}
    assert len(photos(db_engine)) == 1


def test_invalid_image_fails_the_job_permanently(client, headers, wedding, device_headers, fake_storage):
    response = send(client, device_headers, b"this is not an image", job_id="bad-1", filename="x.jpg")
    assert response.status_code == 415
    assert fake_storage.objects == {}
    failed = client.get(f"{URL}/{wedding['id']}/uploads?status=failed", headers=headers).json()
    assert failed["total"] == 1
    item = failed["items"][0]
    assert item["client_job_id"] == "bad-1" and item["device_name"] == "Photographer phone"
    assert "Unsupported" in item["error_message"] and item["attempts"] == 1


def test_truncated_photo_is_rejected_and_recorded(client, device_headers, db_engine):
    data = make_noisy_jpeg()
    assert send(client, device_headers, data[: len(data) // 2], job_id="cut-1").status_code == 415
    assert jobs(db_engine)[0].status == "failed"


def test_storage_outage_fails_the_job_then_a_retry_succeeds(client, device_headers, fake_storage, db_engine):
    data = make_image(color=(70, 80, 90))
    fake_storage.fail_uploads_after = 1
    assert send(client, device_headers, data, job_id="job-r").status_code == 502
    (job,) = jobs(db_engine)
    assert job.status == "failed" and job.attempts == 1 and "storage" in job.error_message.lower()
    assert fake_storage.objects == {} and photos(db_engine) == []

    fake_storage.fail_uploads_after = None
    retry = send(client, device_headers, data, job_id="job-r")
    assert retry.status_code == 201
    (job,) = jobs(db_engine)
    assert job.status == "completed" and job.attempts == 2 and job.error_message is None
    assert len(photos(db_engine)) == 1


def test_empty_and_oversized_files_fail_the_job(client, device_headers, monkeypatch, db_engine):
    assert send(client, device_headers, b"", job_id="empty-1").status_code == 400
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    assert send(client, device_headers, b"\x00" * (1024 * 1024 + 1), job_id="big-1").status_code == 413
    assert {j.client_job_id: j.status for j in jobs(db_engine)} == {"empty-1": "failed", "big-1": "failed"}


def test_admin_can_filter_and_page_upload_jobs(client, headers, wedding, device_headers):
    send(client, device_headers, make_image(color=(10, 10, 10)), job_id="ok-1")
    send(client, device_headers, make_image(color=(90, 90, 90)), job_id="ok-2")
    send(client, device_headers, b"junk", job_id="bad-1")
    everything = client.get(f"{URL}/{wedding['id']}/uploads", headers=headers).json()
    assert everything["total"] == 3
    page = client.get(f"{URL}/{wedding['id']}/uploads?limit=2&offset=2", headers=headers).json()
    assert len(page["items"]) == 1
    done = client.get(f"{URL}/{wedding['id']}/uploads?status=completed", headers=headers).json()
    assert done["total"] == 2
    assert client.get(f"{URL}/{wedding['id']}/uploads?status=bogus", headers=headers).status_code == 422


def test_admin_retry_request_reaches_the_bridge_and_clears_after_resend(client, headers, wedding, device_headers):
    data = make_image(color=(120, 60, 30))
    send(client, device_headers, b"junk-bytes", job_id="job-x")
    job = client.get(f"{URL}/{wedding['id']}/uploads?status=failed", headers=headers).json()["items"][0]
    assert job["retry_requested"] is False
    assert client.post("/api/device/heartbeat", json={}, headers=device_headers).json()["retry_client_job_ids"] == []

    asked = client.post(f"{URL}/{wedding['id']}/uploads/{job['id']}/retry", headers=headers)
    assert asked.status_code == 200 and asked.json()["retry_requested"] is True
    beat = client.post("/api/device/heartbeat", json={}, headers=device_headers).json()
    assert beat["retry_client_job_ids"] == ["job-x"]

    resent = send(client, device_headers, data, job_id="job-x")
    assert resent.status_code == 201
    assert client.post("/api/device/heartbeat", json={}, headers=device_headers).json()["retry_client_job_ids"] == []
    final = client.get(f"{URL}/{wedding['id']}/uploads", headers=headers).json()["items"][0]
    assert final["status"] == "completed" and final["retry_requested"] is False and final["attempts"] == 2


def test_only_failed_uploads_can_be_retried(client, headers, wedding, device_headers):
    send(client, device_headers, make_image(), job_id="fine-1")
    job = client.get(f"{URL}/{wedding['id']}/uploads", headers=headers).json()["items"][0]
    assert client.post(f"{URL}/{wedding['id']}/uploads/{job['id']}/retry", headers=headers).status_code == 409
    unknown = uuid.uuid4()
    assert client.post(f"{URL}/{wedding['id']}/uploads/{unknown}/retry", headers=headers).status_code == 404


def test_retry_of_another_weddings_upload_returns_404(client, headers, wedding, device_headers):
    send(client, device_headers, b"junk-bytes", job_id="job-y")
    job = client.get(f"{URL}/{wedding['id']}/uploads", headers=headers).json()["items"][0]
    other = client.post(URL, json={**SAMPLE, "title": "Other Wedding"}, headers=headers).json()
    assert client.post(f"{URL}/{other['id']}/uploads/{job['id']}/retry", headers=headers).status_code == 404


def test_device_uploads_are_rate_limited_per_device(client, device_headers):
    device_upload_limiter.max_calls = 2
    try:
        statuses = [send(client, device_headers, b"x", job_id=f"j{i}").status_code for i in range(3)]
        assert statuses == [415, 415, 429]
    finally:
        device_upload_limiter.max_calls = 120


def test_revoked_device_cannot_upload(client, headers, wedding, device, device_headers, fake_storage):
    client.post(f"{URL}/{wedding['id']}/devices/{device['id']}/revoke", headers=headers)
    assert send(client, device_headers, make_image()).status_code == 401
    assert fake_storage.objects == {}


def test_device_list_shows_upload_statistics(client, headers, wedding, device_headers):
    send(client, device_headers, make_image(color=(15, 15, 15)), job_id="s-1")
    send(client, device_headers, make_image(color=(95, 95, 95)), job_id="s-2")
    send(client, device_headers, b"junk", job_id="s-3")
    item = client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"][0]
    assert item["uploaded_count"] == 2
    assert item["failed_jobs"] == 1
    assert item["last_upload_at"] is not None


def test_two_copies_of_the_same_job_arriving_together_are_handled(client, device_headers, db_engine, monkeypatch):
    # First the job fails, so it exists but is not finished.
    assert send(client, device_headers, b"junk", job_id="race-1").status_code == 415
    real_find = device_api._find_job
    calls = {"n": 0}

    def blind_at_first(db, device_id, client_job_id):
        calls["n"] += 1
        return None if calls["n"] <= 2 else real_find(db, device_id, client_job_id)

    monkeypatch.setattr(device_api, "_find_job", blind_at_first)
    response = send(client, device_headers, make_image(color=(33, 66, 99)), job_id="race-1")
    assert response.status_code == 201
    (job,) = jobs(db_engine)
    assert job.status == "completed" and job.attempts == 2


def test_deleting_a_photo_keeps_the_job_and_allows_a_resend(client, headers, wedding, device_headers, db_engine):
    data = make_image(color=(5, 100, 200))
    first = send(client, device_headers, data, job_id="del-1").json()
    deleted = client.delete(f"{URL}/{wedding['id']}/photos/{first['photo_id']}", headers=headers)
    assert deleted.status_code == 204
    assert jobs(db_engine)[0].photo_id is None

    again = send(client, device_headers, data, job_id="del-1")
    assert again.status_code == 201
    assert again.json()["photo_id"] != first["photo_id"]


def test_inactive_weddings_still_accept_uploads(client, headers, wedding, device_headers):
    client.patch(f"{URL}/{wedding['id']}", json={"is_active": False}, headers=headers)
    assert send(client, device_headers, make_image(color=(77, 7, 7))).status_code == 201