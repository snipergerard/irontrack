import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.exceptions import InvalidTokenError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)


def _make_settings() -> Settings:
    return Settings(
        jwt_secret_key="unit-test-secret-key-with-sufficient-entropy-32bytes",
        jwt_algorithm="HS256",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
    )


def test_argon2_password_hash_and_verify() -> None:
    raw = "StrongLifter!2026"
    hashed = hash_password(raw)

    assert hashed != raw
    assert hashed.startswith("$argon2")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword!2026", hashed) is False


def test_token_hash_is_deterministic_sha256() -> None:
    digest_a = hash_token("sample-refresh-token")
    digest_b = hash_token("sample-refresh-token")
    digest_other = hash_token("different-refresh-token")

    assert len(digest_a) == 64
    assert digest_a == digest_b
    assert digest_a != digest_other


def test_access_token_roundtrip_and_type_enforcement() -> None:
    settings = _make_settings()
    user_id = uuid.uuid4()

    token, expires_in = create_access_token(user_id, settings)
    assert expires_in == 900

    payload = decode_token(token, settings, expected_type="access")
    assert payload.user_id == user_id
    assert payload.token_type == "access"

    with pytest.raises(InvalidTokenError):
        decode_token(token, settings, expected_type="refresh")


def test_refresh_token_roundtrip_and_type_enforcement() -> None:
    settings = _make_settings()
    user_id = uuid.uuid4()

    token, expires_at = create_refresh_token(user_id, settings)
    assert expires_at > datetime.now(UTC)

    payload = decode_token(token, settings, expected_type="refresh")
    assert payload.user_id == user_id
    assert payload.token_type == "refresh"

    with pytest.raises(InvalidTokenError):
        decode_token(token, settings, expected_type="access")


def test_expired_token_is_rejected() -> None:
    settings = _make_settings()
    now = datetime.now(UTC)
    expired_payload = {
        "sub": str(uuid.uuid4()),
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int((now - timedelta(minutes=30)).timestamp()),
        "exp": int((now - timedelta(minutes=5)).timestamp()),
    }
    raw = jwt.encode(expired_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    with pytest.raises(InvalidTokenError):
        decode_token(raw, settings, expected_type="access")


def test_tampered_signature_is_rejected() -> None:
    settings = _make_settings()
    token, _ = create_access_token(uuid.uuid4(), settings)
    other_settings = Settings(
        jwt_secret_key="a-completely-different-secret-key-for-signature-test",
    )

    with pytest.raises(InvalidTokenError):
        decode_token(token, other_settings, expected_type="access")
