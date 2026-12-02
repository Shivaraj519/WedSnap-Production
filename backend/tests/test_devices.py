import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes import admin_devices
from app.core.security import create_access_token
from app.models.audit_log import AuditLog
from app.models.camera_device import CameraDevice
from tests.helpers import auth_headers

URL = "/api/admin/weddings"
FAKE_ID = str(uuid.uuid4())
SAMPLE = {"title": "Royal Wedding 2026", "partner_one": "Vinutha", "partner_two": "Mayuresh"}
NEW_DEVICE = {"name": "Photographer phone", "device_type": "android"}


@pytest.fixture
def headers(client, create_admin):
    return auth_headers(client, create_admin)


@pytest.fixture
def wedding(client, headers):
    return client.post(URL, json=SAMPLE, headers=headers).json()


def register(client, headers, wedding_id, **overrides):
    return client.post(f"{URL}/{wedding_id}/devices", json={**NEW_DEVICE, **overrides}, headers=headers)


@pytest.fixture
def device(client, headers, wedding):
    return register(client, headers, wedding["id"]).json()


@pytest.fixture
def device_headers(device):
    return {"X-Device-Token": device["token"]}


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("post", f"{URL}/{FAKE_ID}/devices", NEW_DEVICE),
        ("get", f"{URL}/{FAKE_ID}/devices", None),
        ("post", f"{URL}/{FAKE_ID}/devices/{FAKE_ID}/revoke", None),
        ("get", f"{URL}/{FAKE_ID}/uploads", None),
        ("post", f"{URL}/{FAKE_ID}/uploads/{FAKE_ID}/retry", None),
    ],
)
def test_admin_device_endpoints_require_auth(client, method, path, body):
    assert client.request(method.upper(), path, json=body).status_code == 401


def test_register_device_returns_token_once(client, headers, wedding):
    response = register(client, headers, wedding["id"])
    assert response.status_code == 201
    body = response.json()
    assert body["token"].startswith("wsd_") and len(body["token"]) > 40
    assert body["status"] == "pending"
    assert body["device_type"] == "android"
    assert body["uploaded_count"] == 0

    listing = client.get(f"{URL}/{wedding['id']}/devices", headers=headers)
    assert listing.status_code == 200
    assert body["token"] not in listing.text
    assert all("token" not in item for item in listing.json()["items"])


def test_only_a_hash_of_the_token_is_stored(client, headers, wedding, db_engine):
    token = register(client, headers, wedding["id"]).json()["token"]
    with Session(db_engine) as session:
        stored = session.scalars(select(CameraDevice)).one()
    assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert token not in (stored.token_hash, stored.name, str(stored.reported_state))


def test_register_validates_input(client, headers, wedding):
    assert register(client, headers, wedding["id"], device_type="gopro").status_code == 422
    assert register(client, headers, wedding["id"], name="   ").status_code == 422
    assert client.post(
        f"{URL}/{wedding['id']}/devices", json={**NEW_DEVICE, "wedding_id": FAKE_ID}, headers=headers
    ).status_code == 422


def test_register_for_unknown_wedding_returns_404(client, headers):
    assert register(client, headers, FAKE_ID).status_code == 404


def test_device_limit_counts_only_active_devices(client, headers, wedding, monkeypatch):
    monkeypatch.setattr(admin_devices, "MAX_ACTIVE_DEVICES_PER_WEDDING", 2)
    first = register(client, headers, wedding["id"]).json()
    assert register(client, headers, wedding["id"]).status_code == 201
    assert register(client, headers, wedding["id"]).status_code == 409
    client.post(f"{URL}/{wedding['id']}/devices/{first['id']}/revoke", headers=headers)
    assert register(client, headers, wedding["id"]).status_code == 201


def test_device_list_is_per_wedding(client, headers, wedding):
    other = client.post(URL, json={**SAMPLE, "title": "Other Wedding"}, headers=headers).json()
    register(client, headers, wedding["id"], name="Mine")
    register(client, headers, other["id"], name="Theirs")
    names = [d["name"] for d in client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"]]
    assert names == ["Mine"]


def test_device_can_identify_itself(client, wedding, device, device_headers):
    response = client.get("/api/device/me", headers=device_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["device_id"] == device["id"]
    assert body["wedding_slug"] == wedding["slug"]
    assert body["name"] == "Photographer phone"


def test_device_endpoints_reject_bad_credentials(client, create_admin, device):
    admin = create_admin(email="other@wedsnap.app")
    admin_jwt = create_access_token(str(admin.id))
    for token in (None, "garbage", "wsd_notarealtokennotarealtokennotarealtoken", admin_jwt, "wsd_" + "x" * 300):
        headers = {"X-Device-Token": token} if token else {}
        assert client.get("/api/device/me", headers=headers).status_code == 401


def test_revoked_device_is_locked_out_immediately(client, headers, wedding, device, device_headers):
    assert client.get("/api/device/me", headers=device_headers).status_code == 200
    revoked = client.post(f"{URL}/{wedding['id']}/devices/{device['id']}/revoke", headers=headers)
    assert revoked.status_code == 200 and revoked.json()["status"] == "revoked"
    assert revoked.json()["revoked_at"] is not None
    assert client.get("/api/device/me", headers=device_headers).status_code == 401
    # revoking again changes nothing
    assert client.post(
        f"{URL}/{wedding['id']}/devices/{device['id']}/revoke", headers=headers
    ).json()["status"] == "revoked"


def test_revoke_unknown_or_foreign_device_returns_404(client, headers, wedding, device):
    other = client.post(URL, json={**SAMPLE, "title": "Other Wedding"}, headers=headers).json()
    assert client.post(f"{URL}/{wedding['id']}/devices/{FAKE_ID}/revoke", headers=headers).status_code == 404
    assert client.post(f"{URL}/{other['id']}/devices/{device['id']}/revoke", headers=headers).status_code == 404


def test_device_shows_online_after_first_contact(client, headers, wedding, device, device_headers):
    before = client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"][0]
    assert before["status"] == "pending" and before["last_seen_at"] is None
    client.get("/api/device/me", headers=device_headers)
    after = client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"][0]
    assert after["status"] == "online" and after["last_seen_at"] is not None


def test_device_shows_offline_when_silent(client, headers, wedding, device, device_headers, db_engine):
    client.get("/api/device/me", headers=device_headers)
    with Session(db_engine) as session:
        row = session.scalars(select(CameraDevice)).one()
        row.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        session.commit()
    item = client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"][0]
    assert item["status"] == "offline"


def test_heartbeat_stores_state_and_clears_errors(client, headers, wedding, device_headers):
    report = {
        "queue_pending": 4,
        "queue_failed": 1,
        "uploading": True,
        "adb_state": "device",
        "watch_folder_ok": True,
        "bridge_version": "0.1.0",
        "last_error": "Camera cable unplugged",
    }
    response = client.post("/api/device/heartbeat", json=report, headers=device_headers)
    assert response.status_code == 200
    assert response.json()["retry_client_job_ids"] == []
    assert response.json()["wedding_active"] is True

    item = client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"][0]
    assert item["last_error"] == "Camera cable unplugged"
    assert item["reported_state"]["queue_pending"] == 4
    assert item["reported_state"]["adb_state"] == "device"
    assert "last_error" not in item["reported_state"]

    client.post("/api/device/heartbeat", json={"queue_pending": 0}, headers=device_headers)
    item = client.get(f"{URL}/{wedding['id']}/devices", headers=headers).json()["items"][0]
    assert item["last_error"] is None and item["reported_state"]["queue_pending"] == 0


def test_heartbeat_rejects_unknown_fields_and_bad_numbers(client, device_headers):
    assert client.post("/api/device/heartbeat", json={"surprise": 1}, headers=device_headers).status_code == 422
    assert client.post("/api/device/heartbeat", json={"queue_pending": -1}, headers=device_headers).status_code == 422
    assert client.post("/api/device/heartbeat", json={"last_error": "x" * 301}, headers=device_headers).status_code == 422


def test_heartbeat_tells_the_bridge_when_the_wedding_is_inactive(client, headers, wedding, device_headers):
    client.patch(f"{URL}/{wedding['id']}", json={"is_active": False}, headers=headers)
    assert client.post("/api/device/heartbeat", json={}, headers=device_headers).json()["wedding_active"] is False


def test_device_changes_are_audited(client, headers, wedding, device, db_engine):
    client.post(f"{URL}/{wedding['id']}/devices/{device['id']}/revoke", headers=headers)
    with Session(db_engine) as session:
        actions = [r.action for r in session.scalars(select(AuditLog).order_by(AuditLog.id)) if r.action.startswith("device.")]
    assert actions == ["device.created", "device.revoked"]