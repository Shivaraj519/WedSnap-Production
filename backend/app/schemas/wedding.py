import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.slug import SLUG_MAX, SLUG_MIN, SLUG_PATTERN

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
PartnerName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Venue = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Slug = Annotated[str, StringConstraints(min_length=SLUG_MIN, max_length=SLUG_MAX, pattern=SLUG_PATTERN)]

NOT_NULLABLE = ("title", "partner_one", "partner_two", "is_active", "allow_downloads", "retention_days")


class WeddingCreate(BaseModel):
    title: Title
    partner_one: PartnerName
    partner_two: PartnerName
    wedding_date: date | None = None
    venue: Venue | None = None
    slug: Slug | None = None  # generated from the title when omitted
    is_active: bool = True
    allow_downloads: bool = True
    retention_days: int = Field(default=90, ge=1, le=3650)

    @field_validator("venue")
    @classmethod
    def empty_venue_becomes_none(cls, value: str | None) -> str | None:
        return value or None


class WeddingUpdate(BaseModel):
    """Partial update. The slug is intentionally not editable."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    partner_one: PartnerName | None = None
    partner_two: PartnerName | None = None
    wedding_date: date | None = None
    venue: Venue | None = None
    is_active: bool | None = None
    allow_downloads: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=3650)

    @field_validator("venue")
    @classmethod
    def empty_venue_becomes_none(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def required_fields_cannot_be_null(self):
        for name in NOT_NULLABLE:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class WeddingAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    partner_one: str
    partner_two: str
    wedding_date: date | None
    venue: str | None
    is_active: bool
    allow_downloads: bool
    retention_days: int
    has_cover: bool = False
    gallery_url: str | None = None
    created_at: datetime
    updated_at: datetime


class WeddingList(BaseModel):
    items: list[WeddingAdminOut]
    total: int
    limit: int
    offset: int


class WeddingPublic(BaseModel):
    """Only what guests may see. No ids, no admin fields."""

    slug: str
    title: str
    partner_one: str
    partner_two: str
    wedding_date: date | None
    venue: str | None
    allow_downloads: bool
    cover_image_url: str | None = None