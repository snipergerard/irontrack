import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from jwt.exceptions import InvalidTokenError as PyJWTInvalidTokenError
from pwdlib import PasswordHash

from app.core.config import Settings
from app.core.exceptions import InvalidTokenError

TokenType = Literal["access", "refresh"]

_password_hasher = PasswordHash.recommended()
# Pre-computed dummy hash used to equalize login timing when a user does not exist.
_DUMMY_PASSWORD_HASH: str = _password_hasher.hash("irontrack-dummy-timing-guard-password")


@dataclass(frozen=True)
class TokenPayload:
    """Validated claims extracted from an IronTrack JWT."""

    user_id: uuid.UUID
    token_type: TokenType
    jti: str
    expires_at: datetime


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    return _password_hasher.verify(plain_password, hashed_password)


def verify_dummy_password(plain_password: str) -> None:
    """Run constant-time dummy verification to mitigate user enumeration timing attacks."""
    _password_hasher.verify(plain_password, _DUMMY_PASSWORD_HASH)


def hash_token(raw_token: str) -> str:
    """Return deterministic SHA-256 hex digest of a raw refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(user_id: uuid.UUID, settings: Settings) -> tuple[str, int]:
    """Create a short-lived signed JWT access token and return (token, expires_in_seconds)."""
    now = datetime.now(UTC)
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    expires_at = now + expires_delta

    payload = {
        "sub": str(user_id),
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return encoded, int(expires_delta.total_seconds())


def create_refresh_token(user_id: uuid.UUID, settings: Settings) -> tuple[str, datetime]:
    """Create a long-lived signed JWT refresh token and return (token, expires_at_utc)."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)

    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return encoded, expires_at


def decode_token(
    raw_token: str,
    settings: Settings,
    expected_type: TokenType,
) -> TokenPayload:
    """Decode and strictly validate a JWT signature, expiration, type, and subject UUID."""
    try:
        decoded = jwt.decode(
            raw_token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "type", "jti", "exp", "iat"]},
        )
    except PyJWTInvalidTokenError as exc:
        raise InvalidTokenError("Invalid or expired token.") from exc

    token_type = decoded.get("type")
    if token_type != expected_type:
        raise InvalidTokenError("Token type mismatch.")

    sub = decoded.get("sub")
    jti = decoded.get("jti")
    exp = decoded.get("exp")

    if not isinstance(sub, str) or not isinstance(jti, str) or not isinstance(exp, (int, float)):
        raise InvalidTokenError("Malformed token payload.")

    try:
        user_id = uuid.UUID(sub)
    except ValueError as exc:
        raise InvalidTokenError("Invalid token subject.") from exc

    return TokenPayload(
        user_id=user_id,
        token_type=expected_type,
        jti=jti,
        expires_at=datetime.fromtimestamp(exp, tz=UTC),
    )
