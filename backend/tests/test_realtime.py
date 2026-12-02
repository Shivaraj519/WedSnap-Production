import asyncio
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.routes import realtime as realtime_routes
from app.core.rate_limit import websocket_limiter
from app.services.realtime import RealtimeHub, hub
from tests.factories import make_image
from tests.helpers import auth_headers

URL = "/api/admin/weddings"
SAMPLE = {"title": "Royal Wedding 2026", "partner_one": "Vinutha", "partner_two": "Mayuresh"}


@pytest.fixture(autouse=True)
def clean_hub():
    hub.reset()
    yield
    hub.reset()


@pytest.fixture
def live_client(app):
    """One shared event loop for requests and sockets, like the real server."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
def headers(live_client, create_admin):
    return auth_headers(live_client, create_admin)


@pytest.fixture
def wedding(live_client, headers):
    return live_client.post(URL, json=SAMPLE, headers=headers).json()


def socket_url(wedding):
    return f"/api/ws/weddings/{wedding['slug']}"


def upload(client, headers, wedding, color):
    return client.post(
        f"{URL}/{wedding['id']}/photos",
        files={"file": ("IMG.jpg", make_image(color=color), "image/jpeg")},
        headers=headers,
    )


def wait_until_empty(wedding, seconds=2.0):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if hub.count(wedding["id"]) == 0:
            return True
        time.sleep(0.02)
    return False


def test_socket_greets_with_the_latest_photo_number(live_client, headers, wedding):
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        assert ws.receive_json() == {"type": "hello", "latest_seq": 0}
    first = upload(live_client, headers, wedding, (10, 10, 10)).json()
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        assert ws.receive_json() == {"type": "hello", "latest_seq": first["seq"]}


def test_new_upload_is_pushed_without_image_links(live_client, headers, wedding):
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        uploaded = upload(live_client, headers, wedding, (10, 10, 10)).json()
        event = ws.receive_json()
    assert event == {"type": "photo.added", "seq": uploaded["seq"], "photo_id": uploaded["id"]}
    assert "url" not in str(event).lower()


def test_duplicate_upload_sends_no_event(live_client, headers, wedding):
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        first = upload(live_client, headers, wedding, (10, 10, 10)).json()
        assert upload(live_client, headers, wedding, (10, 10, 10)).status_code == 200  # duplicate
        second = upload(live_client, headers, wedding, (200, 10, 10)).json()
        events = [ws.receive_json(), ws.receive_json()]
    assert [e["photo_id"] for e in events] == [first["id"], second["id"]]


def test_camera_bridge_uploads_are_pushed_too(live_client, headers, wedding):
    device = live_client.post(
        f"{URL}/{wedding['id']}/devices", json={"name": "Cam", "device_type": "dslr"}, headers=headers
    ).json()
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        sent = live_client.post(
            "/api/device/photos",
            files={"file": ("a.jpg", make_image(color=(5, 90, 5)), "image/jpeg")},
            headers={"X-Device-Token": device["token"], "X-Client-Job-Id": "job-1"},
        ).json()
        event = ws.receive_json()
    assert event["type"] == "photo.added" and event["photo_id"] == sent["photo_id"]


def test_deleting_or_hiding_a_photo_tells_viewers(live_client, headers, wedding):
    photo = upload(live_client, headers, wedding, (10, 10, 10)).json()
    path = f"{URL}/{wedding['id']}/photos/{photo['id']}"
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        assert live_client.patch(path, json={"status": "hidden"}, headers=headers).status_code == 200
        assert ws.receive_json() == {"type": "photo.removed", "photo_id": photo["id"]}
        assert live_client.patch(path, json={"status": "ready"}, headers=headers).status_code == 200
        shown = ws.receive_json()
        assert shown["type"] == "photo.added" and shown["photo_id"] == photo["id"]
        assert live_client.delete(path, headers=headers).status_code == 204
        assert ws.receive_json() == {"type": "photo.removed", "photo_id": photo["id"]}


def test_hidden_photo_is_not_in_the_guest_gallery(live_client, headers, wedding):
    photo = upload(live_client, headers, wedding, (10, 10, 10)).json()
    path = f"{URL}/{wedding['id']}/photos/{photo['id']}"
    gallery = f"/api/public/weddings/{wedding['slug']}/photos"
    assert live_client.get(gallery).json()["total"] == 1
    live_client.patch(path, json={"status": "hidden"}, headers=headers)
    assert live_client.get(gallery).json()["total"] == 0
    assert live_client.patch(path, json={"status": "deleted"}, headers=headers).status_code == 422


def test_viewers_only_hear_about_their_own_wedding(live_client, headers, wedding):
    other = live_client.post(URL, json={**SAMPLE, "title": "Other Wedding"}, headers=headers).json()
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        elsewhere = upload(live_client, headers, other, (10, 10, 10)).json()
        mine = upload(live_client, headers, wedding, (200, 10, 10)).json()
        event = ws.receive_json()
    assert event["photo_id"] == mine["id"] and event["photo_id"] != elsewhere["id"]


def test_everyone_watching_gets_the_event(live_client, headers, wedding):
    with live_client.websocket_connect(socket_url(wedding)) as one, live_client.websocket_connect(
        socket_url(wedding)
    ) as two:
        one.receive_json()
        two.receive_json()
        assert hub.count(wedding["id"]) == 2
        uploaded = upload(live_client, headers, wedding, (10, 10, 10)).json()
        assert one.receive_json()["photo_id"] == uploaded["id"]
        assert two.receive_json()["photo_id"] == uploaded["id"]


def test_closed_connections_are_forgotten(live_client, wedding):
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        assert hub.count(wedding["id"]) == 1
    assert wait_until_empty(wedding)


def test_unknown_inactive_and_malformed_weddings_are_refused(live_client, headers, wedding):
    for url in ("/api/ws/weddings/does-not-exist", "/api/ws/weddings/Bad_Slug!"):
        with pytest.raises(WebSocketDisconnect):
            with live_client.websocket_connect(url):
                pass
    live_client.patch(f"{URL}/{wedding['id']}", json={"is_active": False}, headers=headers)
    with pytest.raises(WebSocketDisconnect):
        with live_client.websocket_connect(socket_url(wedding)):
            pass


def test_other_websites_are_refused_but_the_gallery_site_is_allowed(live_client, wedding):
    with pytest.raises(WebSocketDisconnect) as refused:
        with live_client.websocket_connect(socket_url(wedding), headers={"origin": "http://evil.example"}):
            pass
    assert refused.value.code == 1008
    with live_client.websocket_connect(socket_url(wedding), headers={"origin": "http://localhost:5173"}) as ws:
        assert ws.receive_json()["type"] == "hello"


def test_idle_connections_get_a_keep_alive_ping(live_client, wedding, monkeypatch):
    monkeypatch.setattr(realtime_routes, "PING_INTERVAL_SECONDS", 0.05)
    with live_client.websocket_connect(socket_url(wedding)) as ws:
        ws.receive_json()
        assert ws.receive_json() == {"type": "ping"}


def test_connection_attempts_are_rate_limited(live_client, wedding):
    websocket_limiter.max_calls = 2
    try:
        for _ in range(2):
            with live_client.websocket_connect(socket_url(wedding)) as ws:
                ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as refused:
            with live_client.websocket_connect(socket_url(wedding)):
                pass
        assert refused.value.code == 1013
    finally:
        websocket_limiter.max_calls = 600


def test_busy_wedding_refuses_extra_connections(live_client, wedding, monkeypatch):
    monkeypatch.setattr(hub, "max_per_wedding", 1)
    with live_client.websocket_connect(socket_url(wedding)) as first:
        first.receive_json()
        with pytest.raises(WebSocketDisconnect) as refused:
            with live_client.websocket_connect(socket_url(wedding)):
                pass
        assert refused.value.code == 1013


class FakeSocket:
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    async def send_json(self, message):
        if self.fail:
            raise RuntimeError("connection lost")
        self.sent.append(message)


def test_hub_drops_dead_connections_while_delivering_to_live_ones():
    local = RealtimeHub()
    good, dead = FakeSocket(), FakeSocket(fail=True)
    local.add("w1", good)
    local.add("w1", dead)
    delivered = asyncio.run(local.broadcast("w1", {"type": "photo.added"}))
    assert delivered == 1
    assert good.sent == [{"type": "photo.added"}]
    assert local.count("w1") == 1


def test_hub_enforces_a_per_wedding_limit_and_ignores_unknown_rooms():
    local = RealtimeHub(max_per_wedding=2)
    assert local.add("w1", FakeSocket()) and local.add("w1", FakeSocket())
    assert local.add("w1", FakeSocket()) is False
    assert local.add("w2", FakeSocket()) is True
    assert asyncio.run(local.broadcast("nobody", {"type": "x"})) == 0
    local.remove("nobody", FakeSocket())


def test_publishing_without_viewers_or_outside_the_server_is_harmless():
    from app.services.realtime import publish

    publish("no-viewers-here", {"type": "photo.added"})
    local_socket = FakeSocket()
    hub.add("w9", local_socket)
    publish("w9", {"type": "photo.added"})  # called from a plain thread: must not raise
    assert local_socket.sent == []