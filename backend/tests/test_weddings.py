import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from tests.helpers import auth_headers

URL = "/api/admin/weddings"
FAKE_ID = str(uuid.uuid4())
SAMPLE = {
    "title": "Royal Wedding 2026",
    "partner_one": "Vinutha",
    "partner_two": "Mayuresh",
    "wedding_date": "2026-12-06",
    "venue": "KEB Samudaya BhavanOpp. UBDT Engineering College Hadadi Road Davanagere, Karnataka",
}


@pytest.fixture
def headers(client, create_admin):
    return auth_headers(client, create_admin)


def create(client, headers, **overrides):
    return client.post(URL, json={**SAMPLE, **overrides}, headers=headers)


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", URL),
        ("post", URL),
        ("get", f"{URL}/{FAKE_ID}"),
        ("patch", f"{URL}/{FAKE_ID}"),
        ("delete", f"{URL}/{FAKE_ID}"),
    ],
)
def test_admin_endpoints_require_auth(client, method, path):
    response = client.request(method.upper(), path, json=SAMPLE)
    assert response.status_code == 401


def test_create_wedding_generates_slug_and_gallery_url(client, headers):
    response = create(client, headers)
    assert response.status_code == 201
    body = response.json()
    assert body["slug"] == "royal-wedding-2026"
    assert body["gallery_url"] == "http://localhost:5173/wedding/royal-wedding-2026"
    assert body["title"] == "Royal Wedding 2026"
    assert body["is_active"] is True
    assert body["allow_downloads"] is True
    assert body["retention_days"] == 90


def test_create_wedding_with_explicit_slug(client, headers):
    response = create(client, headers, slug="asha-and-ravi")
    assert response.status_code == 201
    assert response.json()["slug"] == "asha-and-ravi"


def test_duplicate_slug_returns_409(client, headers):
    assert create(client, headers, slug="asha-and-ravi").status_code == 201
    assert create(client, headers, slug="asha-and-ravi").status_code == 409


def test_generated_slugs_never_collide(client, headers):
    first = create(client, headers).json()["slug"]
    second = create(client, headers)
    assert second.status_code == 201
    assert second.json()["slug"] != first
    assert second.json()["slug"].startswith("royal-wedding-2026-")


@pytest.mark.parametrize("bad_slug", ["Bad Slug", "ab", "-start", "UPPER", "a" * 81])
def test_invalid_slug_returns_422(client, headers, bad_slug):
    assert create(client, headers, slug=bad_slug).status_code == 422


def test_blank_title_returns_422(client, headers):
    assert create(client, headers, title="   ").status_code == 422


@pytest.mark.parametrize("days", [0, 4000])
def test_retention_days_out_of_range_returns_422(client, headers, days):
    assert create(client, headers, retention_days=days).status_code == 422


def test_list_is_paginated(client, headers):
    for title in ("Wedding One", "Wedding Two", "Wedding Three"):
        assert create(client, headers, title=title).status_code == 201
    first = client.get(f"{URL}?limit=2", headers=headers).json()
    second = client.get(f"{URL}?limit=2&offset=2", headers=headers).json()
    assert first["total"] == 3
    assert first["limit"] == 2
    assert len(first["items"]) == 2
    assert len(second["items"]) == 1
    slugs = {item["slug"] for item in first["items"] + second["items"]}
    assert len(slugs) == 3


def test_list_search_filters_results(client, headers):
    create(client, headers, title="Asha and Ravi")
    create(client, headers, title="Meera and Karan", partner_one="Meera", partner_two="Karan")
    result = client.get(f"{URL}?q=meera", headers=headers).json()
    assert result["total"] == 1
    assert result["items"][0]["partner_one"] == "Meera"


def test_get_wedding_by_id(client, headers):
    created = create(client, headers).json()
    response = client.get(f"{URL}/{created['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_unknown_wedding_returns_404(client, headers):
    assert client.get(f"{URL}/{FAKE_ID}", headers=headers).status_code == 404


def test_patch_updates_fields_but_not_slug(client, headers):
    created = create(client, headers).json()
    response = client.patch(
        f"{URL}/{created['id']}",
        json={"title": "New Title", "allow_downloads": False, "retention_days": 30},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "New Title"
    assert body["allow_downloads"] is False
    assert body["retention_days"] == 30
    assert body["slug"] == created["slug"]


def test_patch_can_clear_venue(client, headers):
    created = create(client, headers).json()
    response = client.patch(f"{URL}/{created['id']}", json={"venue": None}, headers=headers)
    assert response.status_code == 200
    assert response.json()["venue"] is None


def test_patch_null_title_returns_422(client, headers):
    created = create(client, headers).json()
    response = client.patch(f"{URL}/{created['id']}", json={"title": None}, headers=headers)
    assert response.status_code == 422


def test_patch_cannot_change_slug(client, headers):
    created = create(client, headers).json()
    response = client.patch(f"{URL}/{created['id']}", json={"slug": "new-slug"}, headers=headers)
    assert response.status_code == 422


def test_patch_unknown_wedding_returns_404(client, headers):
    response = client.patch(f"{URL}/{FAKE_ID}", json={"title": "x"}, headers=headers)
    assert response.status_code == 404


def test_delete_wedding(client, headers):
    created = create(client, headers).json()
    assert client.delete(f"{URL}/{created['id']}", headers=headers).status_code == 204
    assert client.get(f"{URL}/{created['id']}", headers=headers).status_code == 404
    assert client.get(URL, headers=headers).json()["total"] == 0


def test_delete_unknown_wedding_returns_404(client, headers):
    assert client.delete(f"{URL}/{FAKE_ID}", headers=headers).status_code == 404


def test_wedding_changes_are_audited(client, headers, db_engine):
    created = create(client, headers).json()
    client.patch(f"{URL}/{created['id']}", json={"title": "Renamed"}, headers=headers)
    client.delete(f"{URL}/{created['id']}", headers=headers)
    with Session(db_engine) as session:
        actions = [
            row.action
            for row in session.scalars(select(AuditLog).order_by(AuditLog.id))
            if row.action.startswith("wedding.")
        ]
    assert actions == ["wedding.created", "wedding.updated", "wedding.deleted"]