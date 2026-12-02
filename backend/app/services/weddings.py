import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.slug import SLUG_MAX, slugify
from app.models.wedding import Wedding
from app.schemas.wedding import WeddingAdminOut


def slug_exists(db: Session, slug: str) -> bool:
    return db.scalar(select(Wedding.id).where(Wedding.slug == slug)) is not None


def generate_unique_slug(db: Session, title: str) -> str:
    base = slugify(title)
    if len(base) < 3:
        base = "wedding"
    if not slug_exists(db, base):
        return base
    for _ in range(10):
        candidate = f"{base[: SLUG_MAX - 5].rstrip('-')}-{secrets.token_hex(2)}"
        if not slug_exists(db, candidate):
            return candidate
    return f"{base[: SLUG_MAX - 9].rstrip('-')}-{secrets.token_hex(4)}"


def gallery_url_for(slug: str) -> str:
    return f"{get_settings().public_app_url}/wedding/{slug}"


def to_admin_out(wedding: Wedding) -> WeddingAdminOut:
    out = WeddingAdminOut.model_validate(
        {
            "id": wedding.id,
            "slug": wedding.slug,
            "title": wedding.title,
            "partner_one": wedding.partner_one,
            "partner_two": wedding.partner_two,
            "wedding_date": wedding.wedding_date,
            "venue": wedding.venue,
            "is_active": wedding.is_active,
            "allow_downloads": wedding.allow_downloads,
            "retention_days": wedding.retention_days,
            "has_cover": wedding.cover_image_path is not None,
            "created_at": wedding.created_at,
            "updated_at": wedding.updated_at,
        }
    )
    out.gallery_url = gallery_url_for(wedding.slug)
    return out