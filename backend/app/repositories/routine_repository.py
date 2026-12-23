import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.exercise import Exercise
from app.models.routine import Routine, RoutineDay, RoutineExercise


class RoutineRepository:
    """Async repository for user-owned routines, days, and prescribed exercises."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_by_user(self, user_id: uuid.UUID) -> list[Routine]:
        """List all routines owned by user_id with nested days and exercises."""
        stmt = (
            select(Routine)
            .options(
                selectinload(Routine.days)
                .selectinload(RoutineDay.exercises)
                .selectinload(RoutineExercise.exercise)
                .selectinload(Exercise.muscle_groups)
            )
            .where(Routine.user_id == user_id)
            .order_by(Routine.is_active.desc(), Routine.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().unique().all())

    async def get_by_id_and_user(
        self,
        routine_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Routine | None:
        """Fetch a routine only if it belongs to user_id."""
        stmt = (
            select(Routine)
            .options(
                selectinload(Routine.days)
                .selectinload(RoutineDay.exercises)
                .selectinload(RoutineExercise.exercise)
                .selectinload(Exercise.muscle_groups)
            )
            .where(Routine.id == routine_id, Routine.user_id == user_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_routine_day_for_user(
        self,
        routine_day_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> RoutineDay | None:
        """Fetch a routine day only if its parent routine belongs to user_id."""
        stmt = (
            select(RoutineDay)
            .join(Routine, Routine.id == RoutineDay.routine_id)
            .options(
                selectinload(RoutineDay.exercises).selectinload(RoutineExercise.exercise)
            )
            .where(RoutineDay.id == routine_day_id, Routine.user_id == user_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_routine_exercises_for_user(
        self,
        user_id: uuid.UUID,
    ) -> list[RoutineExercise]:
        """Return prescribed exercises from the user's active routines."""
        stmt = (
            select(RoutineExercise)
            .join(RoutineDay, RoutineDay.id == RoutineExercise.routine_day_id)
            .join(Routine, Routine.id == RoutineDay.routine_id)
            .options(
                selectinload(RoutineExercise.exercise).selectinload(Exercise.muscle_groups)
            )
            .where(Routine.user_id == user_id, Routine.is_active.is_(True))
            .order_by(
                Routine.created_at.desc(),
                RoutineDay.day_order.asc(),
                RoutineExercise.sort_order.asc(),
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().unique().all())

    async def create(self, routine: Routine) -> Routine:
        """Persist a new routine graph and return the fully eager-loaded entity."""
        self._session.add(routine)
        await self._session.flush()
        loaded = await self.get_by_id_and_user(routine.id, routine.user_id)
        assert loaded is not None
        return loaded

    async def delete(self, routine: Routine) -> None:
        """Delete a routine and cascade to its days and exercises."""
        await self._session.delete(routine)
        await self._session.flush()
