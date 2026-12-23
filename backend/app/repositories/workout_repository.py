import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.exercise import Exercise
from app.models.workout import WorkoutSession, WorkoutSet


class WorkoutRepository:
    """Async repository for user workout sessions, sets, and analytics queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id_and_user(
        self,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> WorkoutSession | None:
        """Fetch a workout session and its sets strictly scoped to user_id."""
        stmt = (
            select(WorkoutSession)
            .options(selectinload(WorkoutSession.sets).selectinload(WorkoutSet.exercise))
            .where(WorkoutSession.id == session_id, WorkoutSession.user_id == user_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_paginated_for_user(
        self,
        user_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[WorkoutSession], int]:
        """Return paginated workout sessions ordered newest-first alongside total count."""
        count_stmt = (
            select(func.count())
            .select_from(WorkoutSession)
            .where(WorkoutSession.user_id == user_id)
        )
        total = int((await self._session.execute(count_stmt)).scalar_one())

        stmt = (
            select(WorkoutSession)
            .options(selectinload(WorkoutSession.sets).selectinload(WorkoutSet.exercise))
            .where(WorkoutSession.user_id == user_id)
            .order_by(WorkoutSession.started_at.desc(), WorkoutSession.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        items = list(result.scalars().unique().all())
        return items, total

    async def create_session(self, workout_session: WorkoutSession) -> WorkoutSession:
        """Insert a new workout session and return eager-loaded instance."""
        self._session.add(workout_session)
        await self._session.flush()
        loaded = await self.get_by_id_and_user(workout_session.id, workout_session.user_id)
        assert loaded is not None
        return loaded

    async def delete_session(self, workout_session: WorkoutSession) -> None:
        """Delete a workout session and cascade its sets."""
        await self._session.delete(workout_session)
        await self._session.flush()

    async def get_next_set_order(self, session_id: uuid.UUID, exercise_id: uuid.UUID) -> int:
        """Compute the next sequential set_order for a given exercise within a session."""
        stmt = select(func.coalesce(func.max(WorkoutSet.set_order), 0)).where(
            WorkoutSet.session_id == session_id,
            WorkoutSet.exercise_id == exercise_id,
        )
        current_max = int((await self._session.execute(stmt)).scalar_one())
        return current_max + 1

    async def get_set_for_user(
        self,
        session_id: uuid.UUID,
        set_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> WorkoutSet | None:
        """Fetch a workout set strictly verifying ownership through its parent session."""
        stmt = (
            select(WorkoutSet)
            .join(WorkoutSession, WorkoutSession.id == WorkoutSet.session_id)
            .options(selectinload(WorkoutSet.exercise))
            .where(
                WorkoutSet.id == set_id,
                WorkoutSet.session_id == session_id,
                WorkoutSession.user_id == user_id,
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_set(self, workout_set: WorkoutSet) -> WorkoutSet:
        """Insert a workout set and reload it with its exercise relationship."""
        self._session.add(workout_set)
        await self._session.flush()
        stmt = (
            select(WorkoutSet)
            .options(selectinload(WorkoutSet.exercise))
            .where(WorkoutSet.id == workout_set.id)
        )
        loaded = (await self._session.execute(stmt)).scalar_one()
        return loaded

    async def delete_set(self, workout_set: WorkoutSet) -> None:
        """Delete a single logged set."""
        await self._session.delete(workout_set)
        await self._session.flush()

    async def list_completed_sessions_for_exercise(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
    ) -> list[WorkoutSession]:
        """Return completed sessions containing exercise_id, ordered chronologically."""
        stmt = (
            select(WorkoutSession)
            .options(selectinload(WorkoutSession.sets).selectinload(WorkoutSet.exercise))
            .where(
                WorkoutSession.user_id == user_id,
                WorkoutSession.completed_at.is_not(None),
                WorkoutSession.sets.any(WorkoutSet.exercise_id == exercise_id),
            )
            .order_by(WorkoutSession.started_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().unique().all())

    async def list_completed_sessions_with_muscles(
        self,
        user_id: uuid.UUID,
        since: datetime | None = None,
    ) -> list[WorkoutSession]:
        """Return completed sessions with sets, exercises, and muscle mappings for analytics."""
        stmt = (
            select(WorkoutSession)
            .options(
                selectinload(WorkoutSession.sets)
                .selectinload(WorkoutSet.exercise)
                .selectinload(Exercise.muscle_groups)
            )
            .where(
                WorkoutSession.user_id == user_id,
                WorkoutSession.completed_at.is_not(None),
            )
        )
        if since is not None:
            stmt = stmt.where(WorkoutSession.started_at >= since)
        stmt = stmt.order_by(WorkoutSession.started_at.asc())
        result = await self._session.execute(stmt)
        return list(result.scalars().unique().all())
