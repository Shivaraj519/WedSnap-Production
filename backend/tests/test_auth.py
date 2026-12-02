import uuid

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models.admin_user import AdminUser
from app.models.audit_log import AuditLog

EMAIL = "admin@wedsnap.app"
PASSWORD = "correct-horse-battery"


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def audit_actions(engine):
    with Session(engine) as session:
        return [row.action for row in session.scalars(select(AuditLog).order_by(AuditLog.id))]


def test_login_success_returns_token_and_admin(client, create_admin):
    create_admin()
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().jwt_expire_minutes * 60
    assert body["admin"]["email"] == EMAIL
    assert "password" not in response.text
    assert "password_hash" not in response.text


def test_login_updates_last_login(client, create_admin, db_engine):
    create_admin()
    login(client)
    with Session(db_engine) as session:
        admin = session.scalars(select(AdminUser)).one()
        assert admin.last_login_at is not None


def test_login_email_is_case_insensitive(client, create_admin):
    create_admin()
    assert login(client, email="  Admin@WedSnap.APP ").status_code == 200


def test_login_wrong_password_returns_401(client, create_admin):
    create_admin()
    response = login(client, password="not-the-password")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_unknown_email_gives_same_message(client, create_admin):
    create_admin()
    response = login(client, email="nobody@wedsnap.app")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_inactive_admin_returns_401(client, create_admin):
    create_admin(active=False)
    assert login(client).status_code == 401


def test_login_empty_password_returns_422(client):
    response = client.post("/api/auth/login", json={"email": EMAIL, "password": ""})
    assert response.status_code == 422


def test_failed_login_writes_audit_log(client, create_admin, db_engine):
    create_admin()
    login(client, password="not-the-password")
    assert audit_actions(db_engine) == ["admin.login_failed"]
    with Session(db_engine) as session:
        row = session.scalars(select(AuditLog)).one()
        assert "not-the-password" not in str(row.meta)


def test_successful_login_writes_audit_log(client, create_admin, db_engine):
    create_admin()
    login(client)
    assert audit_actions(db_engine) == ["admin.login"]


def test_login_is_rate_limited(client, create_admin):
    create_admin()
    statuses = [login(client, password="wrong-password").status_code for _ in range(10)]
    assert statuses == [401] * 10
    blocked = login(client, password="wrong-password")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_me_with_valid_token(client, create_admin):
    create_admin()
    token = login(client).json()["access_token"]
    response = client.get("/api/auth/me", headers=bearer(token))
    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


def test_me_without_token_returns_401(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_with_garbage_token_returns_401(client):
    assert client.get("/api/auth/me", headers=bearer("garbage")).status_code == 401


def test_me_with_expired_token_returns_401(client, create_admin):
    admin = create_admin()
    token = create_access_token(str(admin.id), expires_minutes=-1)
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_me_for_deactivated_admin_returns_401(client, create_admin, db_engine):
    create_admin()
    token = login(client).json()["access_token"]
    with Session(db_engine) as session:
        admin = session.scalars(select(AdminUser)).one()
        admin.is_active = False
        session.commit()
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_me_for_deleted_admin_returns_401(client, create_admin, db_engine):
    create_admin()
    token = login(client).json()["access_token"]
    with Session(db_engine) as session:
        session.delete(session.scalars(select(AdminUser)).one())
        session.commit()
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_me_rejects_token_with_wrong_type(client, create_admin):
    admin = create_admin()
    token = create_access_token(str(admin.id), token_type="device")
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401