import uuid

import jwt
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import DEVICE_TOKEN_PREFIX, decode_access_token, hash_token
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.camera_device import CameraDevice
from app.services.devices import touch_device

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminUser:
    unauthorized = HTTPException(
        status_code=401,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        claims = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise unauthorized
    if claims.get("type") != "admin":
        raise unauthorized
    try:
        admin_id = uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError):
        raise unauthorized

    admin = db.get(AdminUser, admin_id)
    if admin is None or not admin.is_active:
        raise unauthorized
    return admin


def get_current_device(
    x_device_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> CameraDevice:
    """Authenticates a camera bridge by its secret token (sent as X-Device-Token)."""
    unauthorized = HTTPException(status_code=401, detail="Invalid device token")
    if (
        not x_device_token
        or len(x_device_token) > 200
        or not x_device_token.startswith(DEVICE_TOKEN_PREFIX)
    ):
        raise unauthorized
    device = db.scalar(select(CameraDevice).where(CameraDevice.token_hash == hash_token(x_device_token)))
    if device is None or device.status == "revoked":
        raise unauthorized
    touch_device(db, device)
    return device