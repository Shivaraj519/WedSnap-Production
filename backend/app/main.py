import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.services.storage import StorageError, get_bucket_info

from app import __version__
from app.api.routes import (
    admin_cover,
    admin_devices,
    admin_photos,
    admin_weddings,
    auth,
    devices_api,
    health,
    public,
    realtime,
)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import get_engine

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="WedSnap API",
        version=__version__,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Device-Token",
            "X-Client-Job-Id",
        ],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "Unhandled error on %s %s",
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    # TEMPORARY DATABASE CONNECTION DIAGNOSTIC
    @app.get("/api/db-health", include_in_schema=False)
    def database_health():
        try:
            with get_engine().connect() as connection:
                connection.execute(text("SELECT 1"))

            return {"database": "connected"}

        except Exception:
            logger.exception("Database connectivity check failed")
            return JSONResponse(
                status_code=503,
                content={"database": "unavailable"},
            )


        # TEMPORARY SUPABASE STORAGE DIAGNOSTIC
    @app.get("/api/storage-health", include_in_schema=False)
    def storage_health():
        try:
            get_bucket_info()
            return {"storage": "connected", "bucket": "accessible"}

        except StorageError:
            logger.exception("Supabase Storage connectivity check failed")
            return JSONResponse(
                status_code=503,
                content={"storage": "unavailable"},
            )

        except Exception:
            logger.exception("Unexpected Supabase Storage error")
            return JSONResponse(
                status_code=503,
                content={"storage": "unavailable"},
            )

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(admin_weddings.router, prefix="/api")
    app.include_router(admin_photos.router, prefix="/api")
    app.include_router(admin_cover.router, prefix="/api")
    app.include_router(admin_devices.router, prefix="/api")
    app.include_router(devices_api.router, prefix="/api")
    app.include_router(public.router, prefix="/api")
    app.include_router(realtime.router, prefix="/api")

    return app


app = create_app()