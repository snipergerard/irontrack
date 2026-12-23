import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.core.exceptions import (
    InactiveUserError,
    InvalidCredentialsError,
    TokenReuseDetectedError,
    UserAlreadyExistsError,
)
from app.core.security import create_refresh_token, hash_password, hash_token
from app.models.user import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.auth_service import AuthService


def _make_settings() -> Settings:
    return Settings(
        jwt_secret_key="unit-test-secret-key-with-sufficient-entropy-32bytes",
        jwt_algorithm="HS256",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
    )


def _make_user(is_active: bool = True) -> User:
    return User(
        id=uuid.uuid4(),
        email="athlete@irontrack.io",
        password_hash=hash_password("ValidPass!123"),
        display_name="Alex Lifter",
        unit_preference="kg",
        is_active=is_active,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


async def test_register_raises_when_email_exists() -> None:
    session = AsyncMock()
    user_repo = AsyncMock()
    token_repo = AsyncMock()
    user_repo.get_by_email.return_value = _make_user()

    service = AuthService(session, user_repo, token_repo, _make_settings())

    with pytest.raises(UserAlreadyExistsError):
        await service.register(
            RegisterRequest(
                email="ATHLETE@irontrack.io",
                password="ValidPass!123",
                display_name="Alex",
            )
        )

    session.commit.assert_not_awaited()


async def test_login_raises_on_wrong_password() -> None:
    session = AsyncMock()
    user_repo = AsyncMock()
    token_repo = AsyncMock()
    user_repo.get_by_email.return_value = _make_user()

    service = AuthService(session, user_repo, token_repo, _make_settings())

    with pytest.raises(InvalidCredentialsError):
        await service.login(LoginRequest(email="athlete@irontrack.io", password="WrongPassword"))


async def test_login_raises_on_inactive_user() -> None:
    session = AsyncMock()
    user_repo = AsyncMock()
    token_repo = AsyncMock()
    user_repo.get_by_email.return_value = _make_user(is_active=False)

    service = AuthService(session, user_repo, token_repo, _make_settings())

    with pytest.raises(InactiveUserError):
        await service.login(LoginRequest(email="athlete@irontrack.io", password="ValidPass!123"))


async def test_refresh_reuse_detection_revokes_all_user_tokens_and_commits() -> None:
    settings = _make_settings()
    user = _make_user()
    raw_refresh, expires_at = create_refresh_token(user.id, settings)

    revoked_record = RefreshToken(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        expires_at=expires_at,
        revoked_at=datetime.now(UTC) - timedelta(minutes=1),
    )

    session = AsyncMock()
    user_repo = AsyncMock()
    token_repo = AsyncMock()
    token_repo.get_by_token_hash.return_value = revoked_record

    service = AuthService(session, user_repo, token_repo, settings)

    with pytest.raises(TokenReuseDetectedError):
        await service.refresh_tokens(raw_refresh)

    token_repo.revoke_all_active_for_user.assert_awaited_once()
    call_kwargs = token_repo.revoke_all_active_for_user.call_args.kwargs
    assert call_kwargs["user_id"] == user.id
    session.commit.assert_awaited_once()
