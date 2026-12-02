import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(**overrides):
    values = dict(
        supabase_url="https://abc.supabase.co/",
        supabase_secret_key="key",
        database_url="postgresql://u:p@host:5432/postgres",
        jwt_secret="y" * 40,
    )
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_trailing_slash_removed_from_supabase_url():
    assert make_settings().supabase_url == "https://abc.supabase.co"


def test_supabase_url_path_is_dropped():
    s = make_settings(supabase_url="https://abc.supabase.co/rest/v1/")
    assert s.supabase_url == "https://abc.supabase.co"


def test_invalid_supabase_url_is_rejected():
    with pytest.raises(ValidationError):
        make_settings(supabase_url="abc.supabase.co")


def test_postgresql_url_uses_psycopg_driver():
    s = make_settings(database_url="postgresql://u:p@host:5432/postgres")
    assert s.sqlalchemy_database_url == "postgresql+psycopg://u:p@host:5432/postgres"


def test_postgres_scheme_is_normalised():
    s = make_settings(database_url="postgres://u:p@host:5432/postgres")
    assert s.sqlalchemy_database_url == "postgresql+psycopg://u:p@host:5432/postgres"


def test_short_jwt_secret_is_rejected():
    with pytest.raises(ValidationError):
        make_settings(jwt_secret="too-short")


def test_allowed_origins_are_split_and_cleaned():
    s = make_settings(allowed_origins="http://a.com/, https://b.com ,")
    assert s.allowed_origins_list == ["http://a.com", "https://b.com"]


def test_max_upload_bytes():
    assert make_settings(max_upload_mb=2).max_upload_bytes == 2 * 1024 * 1024