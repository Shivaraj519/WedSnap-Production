import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.health import DatabaseHealthResponse, HealthResponse, StorageHealthResponse
from app.services import storage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])

EXPECTED_TABLES = (
    "admin_users",
    "weddings",
    "camera_devices",
    "photos",
    "upload_jobs",
    "face_search_requests",
    "audit_logs",
)


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="wedsnap-api",
        version=__version__,
        environment=settings.app_env,
    )


@router.get("/health/db", response_model=DatabaseHealthResponse)
def health_db(db: Session = Depends(get_db)) -> DatabaseHealthResponse:
    try:
        found = db.execute(
            text(
                "select count(*) from information_schema.tables "
                "where table_schema = 'public' and table_name = any(:names)"
            ),
            {"names": list(EXPECTED_TABLES)},
        ).scalar_one()
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        raise HTTPException(status_code=503, detail="Database is unreachable")

    if found != len(EXPECTED_TABLES):
        raise HTTPException(
            status_code=503,
            detail=(
                f"Database is reachable but only {found} of {len(EXPECTED_TABLES)} "
                "tables exist. Run the SQL migration."
            ),
        )
    return DatabaseHealthResponse(database="ok", tables_found=found)


@router.get("/health/storage", response_model=StorageHealthResponse)
def health_storage() -> StorageHealthResponse:
    try:
        info = storage.get_bucket_info()
    except storage.StorageError as exc:
        logger.error("Storage health check failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc))

    if info.get("public"):
        raise HTTPException(
            status_code=503,
            detail="Bucket is public. It must be private. Turn off 'Public bucket' in Supabase.",
        )
    return StorageHealthResponse(
        storage="ok",
        bucket=str(info.get("name")),
        public=False,
    )