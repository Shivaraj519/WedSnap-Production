import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

DeviceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
JobStatus = Literal["received", "completed", "duplicate", "failed"]


class DeviceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: DeviceName
    device_type: Literal["android", "dslr"]


class DeviceAdminOut(BaseModel):
    id: uuid.UUID
    wedding_id: uuid.UUID
    name: str
    device_type: str
    status: str  # pending, online, offline or revoked
    last_seen_at: datetime | None
    last_error: str | None
    reported_state: dict
    created_at: datetime
    revoked_at: datetime | None
    uploaded_count: int = 0
    failed_jobs: int = 0
    last_upload_at: datetime | None = None


class DeviceCreated(DeviceAdminOut):
    token: str  # shown once, never stored in readable form


class DeviceList(BaseModel):
    items: list[DeviceAdminOut]


class DeviceInfo(BaseModel):
    device_id: uuid.UUID
    name: str
    device_type: str
    wedding_id: uuid.UUID
    wedding_slug: str
    wedding_title: str


class DeviceHeartbeat(BaseModel):
    """Status report sent by the camera bridge every few seconds."""

    model_config = ConfigDict(extra="forbid")

    queue_pending: int | None = Field(default=None, ge=0, le=1_000_000)
    queue_failed: int | None = Field(default=None, ge=0, le=1_000_000)
    uploading: bool | None = None
    adb_state: str | None = Field(default=None, max_length=50)
    watch_folder_ok: bool | None = None
    bridge_version: str | None = Field(default=None, max_length=30)
    last_error: str | None = Field(default=None, max_length=300)


class HeartbeatResponse(BaseModel):
    server_time: datetime
    wedding_active: bool
    retry_client_job_ids: list[str]


class DeviceUploadOut(BaseModel):
    job_id: uuid.UUID
    photo_id: uuid.UUID
    seq: int
    status: Literal["completed", "duplicate"]
    duplicate: bool
    sha256: str
    width: int | None
    height: int | None


class UploadJobOut(BaseModel):
    id: uuid.UUID
    device_id: uuid.UUID | None
    device_name: str | None
    client_job_id: str
    original_filename: str
    size_bytes: int | None
    status: str
    attempts: int
    error_message: str | None
    retry_requested: bool
    photo_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class UploadJobList(BaseModel):
    items: list[UploadJobOut]
    total: int
    limit: int
    offset: int