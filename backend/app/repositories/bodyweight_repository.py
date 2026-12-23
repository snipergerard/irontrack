import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bodyweight import BodyweightLog


class BodyweightRepository:
    """Async repository for calendar-dated user bodyweight logs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_user_and_date(
        self,
        user_id: uuid.UUID,
        logged_date: date,
    ) -> BodyweightLog | None:
        """Fetch an existing bodyweight entry for a user on a specific calendar date."""
        stmt = select(BodyweightLog).where(
            BodyweightLog.user_id == user_id,
            BodyweightLog.logged_date == logged_date,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_and_user(
        self,
        log_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> BodyweightLog | None:
        """Fetch a bodyweight log strictly scoped to user_id."""
        stmt = select(BodyweightLog).where(
            BodyweightLog.id == log_id,
            BodyweightLog.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[BodyweightLog]:
        """List bodyweight entries chronologically for user_id with optional date bounds."""
        stmt = select(BodyweightLog).where(BodyweightLog.user_id == user_id)
        if start_date is not None:
            stmt = stmt.where(BodyweightLog.logged_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(BodyweightLog.logged_date <= end_date)
        stmt = stmt.order_by(BodyweightLog.logged_date.asc())
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def create(self, entry: BodyweightLog) -> BodyweightLog:
        """Insert a new bodyweight entry."""
        self._session.add(entry)
        await self._session.flush()
        await self._session.refresh(entry)
        return entry

    async def delete(self, entry: BodyweightLog) -> None:
        """Delete a bodyweight entry."""
        await self._session.delete(entry)
        await self._session.flush()
