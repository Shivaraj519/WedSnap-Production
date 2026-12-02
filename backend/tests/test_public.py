from datetime import date

from app.models.wedding import Wedding


def make_wedding(db_session, slug="vinutha-and-mayuresh", **overrides):
    values = dict(
        slug=slug,
        title="Vinutha & Mayuresh",
        partner_one="Vinutha",
        partner_two="Mayuresh",
        wedding_date=date(2026, 12, 6),
        venue="KEB Samudaya Bhavan Opp. UBDT Engineering College Hadadi Road Davanagere, Karnataka",
    )
    values.update(overrides)
    wedding = Wedding(**values)
    db_session.add(wedding)
    db_session.commit()
    return wedding


def test_public_wedding_returns_only_guest_safe_fields(client, db_session):
    make_wedding(db_session)
    response = client.get("/api/public/weddings/vinutha-and-mayuresh")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "slug",
        "title",
        "partner_one",
        "partner_two",
        "wedding_date",
        "venue",
        "allow_downloads",
        "cover_image_url",
    }
    assert body["title"] == "Vinutha & Mayuresh"
    assert body["wedding_date"] == "2026-12-06"


def test_unknown_wedding_returns_404(client):
    assert client.get("/api/public/weddings/does-not-exist").status_code == 404


def test_inactive_wedding_returns_404(client, db_session):
    make_wedding(db_session, is_active=False)
    assert client.get("/api/public/weddings/vinutha-and-mayuresh").status_code == 404


def test_malformed_slug_returns_404(client):
    assert client.get("/api/public/weddings/Bad_Slug!").status_code == 404


def test_download_flag_is_reflected(client, db_session):
    make_wedding(db_session, allow_downloads=False)
    body = client.get("/api/public/weddings/vinutha-and-mayuresh").json()
    assert body["allow_downloads"] is False


def test_public_endpoint_is_rate_limited(client):
    statuses = [
        client.get("/api/public/weddings/unknown-wedding").status_code
        for _ in range(300)
    ]
    assert set(statuses) == {404}
    assert client.get("/api/public/weddings/unknown-wedding").status_code == 429