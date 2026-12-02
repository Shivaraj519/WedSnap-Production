import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PhotoUploadOut(BaseModel):
    id: uuid.UUID
    seq: int
    duplicate: bool
    sha256: str
    original_filename: str
    content_type: str
    size_bytes: int
    width: int | None
    height: int | None
    created_at: datetime


class PhotoAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seq: int
    original_filename: str
    content_type: str
    size_bytes: int
    width: int | None
    height: int | None
    taken_at: datetime | None
    status: str
    created_at: datetime
    thumb_url: str | None = None


class PhotoAdminList(BaseModel):
    items: list[PhotoAdminOut]
    total: int
    limit: int
    offset: int