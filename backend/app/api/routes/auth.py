from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.config import get_settings
from app.core.rate_limit import get_client_ip, login_limiter
from app.core.security import create_access_token, get_dummy_hash, verify_password
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.auth import AdminPublic, LoginRequest, TokenResponse
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    ip = get_client_ip(request)
    if not login_limiter.check(ip):
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Please wait a minute and try again.",
            headers={"Retry-After": str(login_limiter.window_seconds)},
        )

    email = payload.email.strip().lower()
    admin = db.execute(
        select(AdminUser).where(func.lower(AdminUser.email) == email)
    ).scalar_one_or_none()

    # Always run one password check, so unknown emails cost the same time as real ones.
    password_ok = verify_password(
        payload.password, admin.password_hash if admin else get_dummy_hash()
    )

    if admin is None or not password_ok or not admin.is_active:
        record_audit(
            db,
            actor_type="system",
            action="admin.login_failed",
            meta={"email": email[:254]},
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    admin.last_login_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_type="admin",
        actor_id=admin.id,
        action="admin.login",
        entity_type="admin_user",
        entity_id=admin.id,
        ip_address=ip,
    )
    db.commit()

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(admin.id)),
        token_type="bearer",
        expires_in=settings.jwt_expire_minutes * 60,
        admin=AdminPublic.model_validate(admin),
    )


@router.get("/me", response_model=AdminPublic)
def me(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
    return admin