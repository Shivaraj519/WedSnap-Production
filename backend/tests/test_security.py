import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    check_password_policy,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_and_verify_roundtrip():
    hashed = hash_password("correct-horse-battery")
    assert hashed != "correct-horse-battery"
    assert verify_password("correct-horse-battery", hashed) is True


def test_wrong_password_fails():
    hashed = hash_password("correct-horse-battery")
    assert verify_password("wrong-password-here", hashed) is False


def test_same_password_gives_different_hashes():
    assert hash_password("correct-horse-battery") != hash_password("correct-horse-battery")


def test_password_over_72_bytes_rejected_on_hash():
    with pytest.raises(ValueError):
        hash_password("a" * 73)


def test_verify_never_crashes_on_garbage_hash():
    assert verify_password("anything", "not-a-real-hash") is False


def test_access_token_roundtrip():
    token = create_access_token("user-123")
    claims = decode_access_token(token)
    assert claims["sub"] == "user-123"
    assert claims["type"] == "admin"


def test_expired_token_is_rejected():
    token = create_access_token("user-123", expires_minutes=-1)
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token)


def test_tampered_token_is_rejected():
    token = create_access_token("user-123")
    tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(tampered)


def test_token_signed_with_other_secret_is_rejected():
    forged = jwt.encode(
        {"sub": "user-123", "iat": 1, "exp": 9999999999, "type": "admin"},
        "z" * 40,
        algorithm="HS256",
    )
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(forged)


def test_password_policy_accepts_good_password():
    assert check_password_policy("correct-horse-battery") is None


def test_password_policy_rejects_short():
    assert "at least" in check_password_policy("short1!")


def test_password_policy_rejects_repetitive():
    assert "repetitive" in check_password_policy("a" * 20).lower()


def test_password_policy_rejects_too_long():
    assert "at most" in check_password_policy("a-b-c-d-e-" * 9)