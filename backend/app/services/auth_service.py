from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import (
    InactiveUserError,
    InvalidCredentialsError,
    InvalidTokenError,
    TokenReuseDetectedError,
    UserAlreadyExistsError,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_dummy_password,
    verify_password,
)
from app.models.user import RefreshToken, User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
)


class AuthService:
    """Application service handling registration, login, JWT rotation, and reuse detection."""

    def __init__(
        self,
        session: AsyncSession,
        user_repository: UserRepository,
        refresh_token_repository: RefreshTokenRepository,
        settings: Settings,
    ) -> None:
        self._session = session
        self._user_repository = user_repository
        self._refresh_token_repository = refresh_token_repository
        self._settings = settings

    async def register(self, payload: RegisterRequest) -> AuthResponse:
        """Register a new athlete account and issue an initial JWT token pair."""
        normalized_email = payload.email.lower().strip()
        existing = await self._user_repository.get_by_email(normalized_email)
        if existing is not None:
            raise UserAlreadyExistsError()

        user = User(
            email=normalized_email,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name.strip(),
            unit_preference=payload.unit_preference.value,
            is_active=True,
        )
        created_user = await self._user_repository.create(user)
        tokens, _ = await self._issue_and_persist_tokens(created_user)
        await self._session.commit()

        return AuthResponse(
            user=UserResponse.model_validate(created_user),
            tokens=tokens,
        )

    async def login(self, payload: LoginRequest) -> AuthResponse:
        """Authenticate an athlete with email/password and issue a fresh token pair."""
        normalized_email = payload.email.lower().strip()
        user = await self._user_repository.get_by_email(normalized_email)

        if user is None:
            verify_dummy_password(payload.password)
            raise InvalidCredentialsError()

        if not verify_password(payload.password, user.password_hash):
            raise InvalidCredentialsError()

        if not user.is_active:
            raise InactiveUserError()

        tokens, _ = await self._issue_and_persist_tokens(user)
        await self._session.commit()

        return AuthResponse(
            user=UserResponse.model_validate(user),
            tokens=tokens,
        )

    async def refresh_tokens(self, raw_refresh_token: str) -> TokenPairResponse:
        """Rotate a valid refresh token, or revoke all user sessions on token reuse."""
        token_payload = decode_token(
            raw_refresh_token,
            self._settings,
            expected_type="refresh",
        )
        token_digest = hash_token(raw_refresh_token)
        stored_token = await self._refresh_token_repository.get_by_token_hash(token_digest)

        if stored_token is None or stored_token.user_id != token_payload.user_id:
            raise InvalidTokenError("Refresh token is not recognized.")

        now = datetime.now(UTC)

        # Reuse Detection: presenting an already rotated or revoked refresh token
        # indicates potential token theft -> immediately revoke ALL active sessions.
        if stored_token.revoked_at is not None:
            await self._refresh_token_repository.revoke_all_active_for_user(
                user_id=stored_token.user_id,
                revoked_at=now,
            )
            await self._session.commit()
            raise TokenReuseDetectedError()

        if stored_token.expires_at <= now:
            await self._refresh_token_repository.revoke_token(stored_token, revoked_at=now)
            await self._session.commit()
            raise InvalidTokenError("Refresh token has expired.")

        user = await self._user_repository.get_by_id(stored_token.user_id)
        if user is None:
            raise InvalidTokenError("User associated with token no longer exists.")
        if not user.is_active:
            raise InactiveUserError()

        new_tokens, new_token_row = await self._issue_and_persist_tokens(user)
        await self._refresh_token_repository.revoke_token(
            stored_token,
            revoked_at=now,
            replaced_by_token_id=new_token_row.id,
        )
        await self._session.commit()
        return new_tokens

    async def logout(self, raw_refresh_token: str) -> None:
        """Revoke the provided refresh token if it exists and is still active."""
        token_digest = hash_token(raw_refresh_token)
        stored_token = await self._refresh_token_repository.get_by_token_hash(token_digest)
        if stored_token is not None and stored_token.revoked_at is None:
            await self._refresh_token_repository.revoke_token(
                stored_token,
                revoked_at=datetime.now(UTC),
            )
            await self._session.commit()

    async def get_user_from_access_token(self, raw_access_token: str) -> User:
        """Resolve and validate the authenticated user from a Bearer access token."""
        token_payload = decode_token(
            raw_access_token,
            self._settings,
            expected_type="access",
        )
        user = await self._user_repository.get_by_id(token_payload.user_id)
        if user is None:
            raise InvalidTokenError("User not found.")
        if not user.is_active:
            raise InactiveUserError()
        return user

    async def _issue_and_persist_tokens(
        self,
        user: User,
    ) -> tuple[TokenPairResponse, RefreshToken]:
        """Generate access/refresh JWTs and persist the SHA-256 hash of the refresh token."""
        access_token, expires_in = create_access_token(user.id, self._settings)
        refresh_token, refresh_expires_at = create_refresh_token(user.id, self._settings)

        refresh_record = RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_expires_at,
        )
        created_record = await self._refresh_token_repository.create(refresh_record)

        token_pair = TokenPairResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
        )
        return token_pair, created_record
