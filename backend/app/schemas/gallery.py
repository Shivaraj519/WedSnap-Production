import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class PublicPhoto(BaseModel):
    """What a guest may know about a photo. Image links are temporary and private."""

    id: uuid.UUID
    seq: int
    width: int | None
    height: int | None
    taken_at: datetime | None
    created_at: datetime
    original_filename: str
    thumb_url: str | None
    preview_url: str | None


class PublicPhotoPage(BaseModel):
    items: list[PublicPhoto]
    has_more: bool
    total: int
    latest_seq: int


class CoverOut(BaseModel):
    has_cover: bool
    cover_image_url: str | None = None


class PhotoStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ready", "hidden"]