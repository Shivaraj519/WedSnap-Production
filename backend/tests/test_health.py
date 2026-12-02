from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_db
from app.services import storage


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one(self):
        return self.value


class FakeSession:
    def __init__(self, tables_found=7, fail=False):
        self.tables_found = tables_found
        self.fail = fail

    def execute(self, *args, **kwargs):
        if self.fail:
            raise SQLAlchemyError("connection refused: secret-host-details")
        return FakeResult(self.tables_found)

    def close(self):
        pass


def test_health_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "wedsnap-api"


def test_unknown_route_returns_404_json(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert "detail" in response.json()


def test_cors_allows_configured_origin(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_blocks_unknown_origin(client):
    response = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_health_db_ok(app, client):
    app.dependency_overrides[get_db] = lambda: FakeSession(tables_found=7)
    response = client.get("/api/health/db")
    assert response.status_code == 200
    assert response.json() == {"database": "ok", "tables_found": 7}


def test_health_db_missing_tables(app, client):
    app.dependency_overrides[get_db] = lambda: FakeSession(tables_found=3)
    response = client.get("/api/health/db")
    assert response.status_code == 503
    assert "migration" in response.json()["detail"]


def test_health_db_failure_does_not_leak_details(app, client):
    app.dependency_overrides[get_db] = lambda: FakeSession(fail=True)
    response = client.get("/api/health/db")
    assert response.status_code == 503
    assert "secret-host-details" not in response.text


def test_health_storage_ok_when_bucket_private(client, monkeypatch):
    monkeypatch.setattr(storage, "get_bucket_info", lambda: {"name": "wedding-photos", "public": False})
    response = client.get("/api/health/storage")
    assert response.status_code == 200
    assert response.json()["public"] is False


def test_health_storage_fails_when_bucket_public(client, monkeypatch):
    monkeypatch.setattr(storage, "get_bucket_info", lambda: {"name": "wedding-photos", "public": True})
    response = client.get("/api/health/storage")
    assert response.status_code == 503
    assert "private" in response.json()["detail"]


def test_health_storage_reports_storage_error(client, monkeypatch):
    def boom():
        raise storage.StorageError("Supabase rejected the secret key")

    monkeypatch.setattr(storage, "get_bucket_info", boom)
    response = client.get("/api/health/storage")
    assert response.status_code == 503
    assert response.json()["detail"] == "Supabase rejected the secret key"