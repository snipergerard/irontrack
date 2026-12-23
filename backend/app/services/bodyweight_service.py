import uuid
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.bodyweight import BodyweightLog
from app.repositories.bodyweight_repository import BodyweightRepository
from app.schemas.bodyweight import BodyweightLogResponse, BodyweightUpsertRequest


class BodyweightService:
    """Application service for calendar-date idempotent bodyweight logging."""

    def __init__(
        self,
        session: AsyncSession,
        bodyweight_repository: BodyweightRepository,
    ) -> None:
        self._session = session
        self._bodyweight_repository = bodyweight_repository

    async def upsert_log(
        self,
        user_id: uuid.UUID,
        payload: BodyweightUpsertRequest,
    ) -> BodyweightLogResponse:
        """Insert a bodyweight entry or update the existing record for the same calendar date."""
        existing = await self._bodyweight_repository.get_by_user_and_date(
            user_id=user_id,
            logged_date=payload.logged_date,
        )
        cleaned_notes = payload.notes.strip() if payload.notes else None

        if existing is not None:
            existing.weight_kg = payload.weight_kg
            existing.notes = cleaned_notes
            await self._session.commit()
            await self._session.refresh(existing)
            return BodyweightLogResponse.model_validate(existing)

        entry = BodyweightLog(
            user_id=user_id,
            logged_date=payload.logged_date,
            weight_kg=payload.weight_kg,
            notes=cleaned_notes,
        )
        created = await self._bodyweight_repository.create(entry)
        await self._session.commit()
        return BodyweightLogResponse.model_validate(created)

    async def list_logs(
        self,
        user_id: uuid.UUID,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[BodyweightLogResponse]:
        """Return chronological bodyweight entries owned by user_id."""
        rows = await self._bodyweight_repository.list_for_user(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
        )
        return [BodyweightLogResponse.model_validate(row) for row in rows]

    async def delete_log(self, user_id: uuid.UUID, log_id: uuid.UUID) -> None:
        """Delete a bodyweight log owned by user_id."""
        entry = await self._bodyweight_repository.get_by_id_and_user(log_id, user_id)
        if entry is None:
            raise NotFoundError("Bodyweight log not found.")
        await self._bodyweight_repository.delete(entry)
        await self._session.commit()
