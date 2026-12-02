import uuid

import pytest

from app.models.photo import Photo
from app.models.wedding import Wedding
from app.services.photos import ingest_photo
from tests.factories import make_image

GALLERY = "/api/public/weddings/vinutha-and-mayuresh/photos"


@pytest.fixture
def wedding(db_session):
    wedding = Wedding(slug="vinutha-and-mayuresh", title="Vinutha & Mayuresh", partner_one="Vinutha", partner_two="Mayuresh")
    db_session.add(wedding)
    db_session.commit()
    return wedding


def add_photos(db_session, fake_storage, wedding, count):
    photos = []
    for index in range(count):
        result = ingest_photo(
            db_session, fake_storage, wedding, make_image(color=(index * 45 + 10, 80, 120)), f"IMG_{index:04d}.jpg"
        )
        photos.append(result.photo)
    return photos


def test_empty_gallery(client, wedding):
    body = client.get(GALLERY).json()
    assert body == {"items": [], "has_more": False, "total": 0, "latest_seq": 0}


def test_gallery_lists_newest_first_with_guest_safe_fields(client, db_session, fake_storage, wedding):
    photos = add_photos(db_session, fake_storage, wedding, 3)
    response = client.get(GALLERY)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["total"] == 3
    assert body["latest_seq"] == photos[-1].seq
    assert [item["id"] for item in body["items"]] == [str(p.id) for p in reversed(photos)]
    item = body["items"][0]
    assert set(item) == {
        "id", "seq", "width", "height", "taken_at", "created_at",
        "original_filename", "thumb_url", "preview_url",
    }
    assert "/thumb.jpg" in item["thumb_url"] and "/preview.jpg" in item["preview_url"]
    assert "original" not in item["thumb_url"] and "original" not in item["preview_url"]


def test_gallery_pages_backwards_with_before(client, db_session, fake_storage, wedding):
    add_photos(db_session, fake_storage, wedding, 5)
    first = client.get(f"{GALLERY}?limit=2").json()
    assert len(first["items"]) == 2 and first["has_more"] is True
    second = client.get(f"{GALLERY}?limit=2&before={first['items'][-1]['seq']}").json()
    third = client.get(f"{GALLERY}?limit=2&before={second['items'][-1]['seq']}").json()
    assert len(second["items"]) == 2 and second["has_more"] is True
    assert len(third["items"]) == 1 and third["has_more"] is False
    ids = [i["id"] for page in (first, second, third) for i in page["items"]]
    assert len(set(ids)) == 5


def test_gallery_catches_up_oldest_first_with_after(client, db_session, fake_storage, wedding):
    photos = add_photos(db_session, fake_storage, wedding, 5)
    body = client.get(f"{GALLERY}?after={photos[1].seq}&limit=2").json()
    assert [i["seq"] for i in body["items"]] == [photos[2].seq, photos[3].seq]
    assert body["has_more"] is True
    rest = client.get(f"{GALLERY}?after={photos[3].seq}").json()
    assert [i["seq"] for i in rest["items"]] == [photos[4].seq]
    assert rest["has_more"] is False
    nothing = client.get(f"{GALLERY}?after={photos[4].seq}").json()
    assert nothing["items"] == []


def test_gallery_rejects_before_and_after_together(client, wedding):
    assert client.get(f"{GALLERY}?before=5&after=1").status_code == 400


def test_hidden_photos_are_not_listed(client, db_session, fake_storage, wedding):
    photos = add_photos(db_session, fake_storage, wedding, 2)
    photos[0].status = "hidden"
    db_session.commit()
    body = client.get(GALLERY).json()
    assert [i["id"] for i in body["items"]] == [str(photos[1].id)]
    assert body["total"] == 1


def test_gallery_hides_unknown_and_inactive_weddings(client, db_session, wedding):
    assert client.get("/api/public/weddings/nope-nope/photos").status_code == 404
    wedding.is_active = False
    db_session.commit()
    assert client.get(GALLERY).status_code == 404


def test_gallery_reports_502_when_signing_fails(client, db_session, fake_storage, wedding):
    add_photos(db_session, fake_storage, wedding, 1)
    fake_storage.fail_signing = True
    assert client.get(GALLERY).status_code == 502


def test_download_redirects_to_original_with_filename(client, db_session, fake_storage, wedding):
    photo = add_photos(db_session, fake_storage, wedding, 1)[0]
    response = client.get(f"{GALLERY}/{photo.id}/download", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["cache-control"] == "no-store"
    location = response.headers["location"]
    assert location.startswith("https://fake.storage.test/")
    assert "/original.jpg" in location
    assert "download=IMG_0000.jpg" in location
    assert "expires=300" in location


def test_download_can_be_turned_off(client, db_session, fake_storage, wedding):
    photo = add_photos(db_session, fake_storage, wedding, 1)[0]
    wedding.allow_downloads = False
    db_session.commit()
    assert client.get(f"{GALLERY}/{photo.id}/download", follow_redirects=False).status_code == 403


def test_download_unknown_hidden_or_foreign_photo_returns_404(client, db_session, fake_storage, wedding):
    mine = add_photos(db_session, fake_storage, wedding, 2)
    other = Wedding(slug="other-wedding", title="Other", partner_one="A", partner_two="B")
    db_session.add(other)
    db_session.commit()
    foreign = add_photos(db_session, fake_storage, other, 1)[0]
    mine[0].status = "hidden"
    db_session.commit()

    for photo_id in (uuid.uuid4(), mine[0].id, foreign.id):
        assert client.get(f"{GALLERY}/{photo_id}/download", follow_redirects=False).status_code == 404


def test_download_reports_502_when_signing_fails(client, db_session, fake_storage, wedding):
    photo = add_photos(db_session, fake_storage, wedding, 1)[0]
    fake_storage.fail_signing = True
    assert client.get(f"{GALLERY}/{photo.id}/download", follow_redirects=False).status_code == 502


def test_gallery_and_download_are_rate_limited(client, db_session, fake_storage, wedding):
    from app.core.rate_limit import download_limiter, gallery_limiter

    gallery_limiter.max_calls = 3
    download_limiter.max_calls = 2
    try:
        assert [client.get(GALLERY).status_code for _ in range(3)] == [200, 200, 200]
        assert client.get(GALLERY).status_code == 429
        random_id = uuid.uuid4()
        statuses = [client.get(f"{GALLERY}/{random_id}/download", follow_redirects=False).status_code for _ in range(3)]
        assert statuses == [404, 404, 429]
    finally:
        gallery_limiter.max_calls = 1200
        download_limiter.max_calls = 600