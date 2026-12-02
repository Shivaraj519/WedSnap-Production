import os

# Set test values BEFORE the app is imported, so tests never use your real .env.
os.environ["APP_ENV"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:5173"
os.environ["PUBLIC_APP_URL"] = "http://localhost:5173"
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"
os.environ["SUPABASE_SECRET_KEY"] = "test-secret-key"
os.environ["SUPABASE_STORAGE_BUCKET"] = "wedding-photos"
os.environ["DATABASE_URL"] = "postgresql://user:pass@localhost:5432/postgres"
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40
os.environ["BCRYPT_ROUNDS"] = "4"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401  (registers all tables)
from app.core.rate_limit import clear_all_limiters  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.admin_user import AdminUser  # noqa: E402
from app.services.storage import get_storage  # noqa: E402
from tests.fakes import FakeStorage  # noqa: E402


@pytest.fixture(autouse=True)
def reset_rate_limits():
    clear_all_limiters()
    yield
    clear_all_limiters()


@pytest.fixture
def db_engine():
    """A throw-away in-memory database. Your real Supabase data is never touched."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db_session(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def fake_storage():
    """In-memory stand-in for the Supabase bucket."""
    return FakeStorage()


@pytest.fixture
def app(session_factory, fake_storage):
    application = create_app()

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_storage] = lambda: fake_storage
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def create_admin(db_session):
    def _create(
        email="admin@wedsnap.app",
        password="correct-horse-battery",
        active=True,
        name="Test Admin",
    ):
        admin = AdminUser(
            email=email,
            password_hash=hash_password(password),
            display_name=name,
            is_active=active,
        )
        db_session.add(admin)
        db_session.commit()
        return admin

    return _create