import uuid
from datetime import datetime

from sqlalchemy import CursorResult, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import RefreshToken


class RefreshTokenRepository:
    """Async repository for persisted SHA-256 hashed refresh tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, refresh_token: RefreshToken) -> RefreshToken:
        """Insert a new hashed refresh token record."""
        self._session.add(refresh_token)
        await self._session.flush()
        return refresh_token

    async def get_by_token_hash(self, token_hash: str) -> RefreshToken | None:
        """Retrieve a persisted refresh token by its SHA-256 hash."""
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def revoke_token(
        self,
        refresh_token: RefreshToken,
        revoked_at: datetime,
        replaced_by_token_id: uuid.UUID | None = None,
    ) -> None:
        """Mark a single refresh token as revoked and optionally link its successor."""
        refresh_token.revoked_at = revoked_at
        if replaced_by_token_id is not None:
            refresh_token.replaced_by_token_id = replaced_by_token_id
        await self._session.flush()

    async def revoke_all_active_for_user(
        self,
        user_id: uuid.UUID,
        revoked_at: datetime,
    ) -> int:
        """Revoke all currently active refresh tokens owned by a user (reuse detection)."""
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        result = await self._session.execute(stmt)
        await self._session.flush()
        if isinstance(result, CursorResult):
            return int(result.rowcount or 0)
        return 0
