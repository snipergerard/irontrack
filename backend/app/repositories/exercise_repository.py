import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import MuscleGroup
from app.models.exercise import Exercise, ExerciseMuscleGroup


class ExerciseRepository:
    """Async repository for global and user-custom exercises."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_visible(
        self,
        user_id: uuid.UUID,
        muscle_group: MuscleGroup | None = None,
        search: str | None = None,
    ) -> list[Exercise]:
        """List all global catalog exercises plus custom exercises owned by user_id."""
        stmt = (
            select(Exercise)
            .options(selectinload(Exercise.muscle_groups))
            .where(or_(Exercise.user_id.is_(None), Exercise.user_id == user_id))
        )

        if muscle_group is not None:
            stmt = stmt.where(
                Exercise.muscle_groups.any(
                    ExerciseMuscleGroup.muscle_group == muscle_group.value
                )
            )

        if search is not None and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(Exercise.name.ilike(pattern))

        stmt = stmt.order_by(Exercise.name.asc())
        result = await self._session.execute(stmt)
        return list(result.scalars().unique().all())

    async def get_by_id(self, exercise_id: uuid.UUID) -> Exercise | None:
        """Fetch an exercise by primary key with its muscle groups eager-loaded."""
        stmt = (
            select(Exercise)
            .options(selectinload(Exercise.muscle_groups))
            .where(Exercise.id == exercise_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_visible_by_ids(
        self,
        user_id: uuid.UUID,
        exercise_ids: set[uuid.UUID],
    ) -> dict[uuid.UUID, Exercise]:
        """Fetch all requested exercises that are visible (global or owned by user_id)."""
        if not exercise_ids:
            return {}
        stmt = (
            select(Exercise)
            .options(selectinload(Exercise.muscle_groups))
            .where(
                Exercise.id.in_(exercise_ids),
                or_(Exercise.user_id.is_(None), Exercise.user_id == user_id),
            )
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().unique().all()
        return {row.id: row for row in rows}

    async def exists_user_exercise_name(
        self,
        user_id: uuid.UUID,
        name: str,
        exclude_exercise_id: uuid.UUID | None = None,
    ) -> bool:
        """Check whether user_id already has a custom exercise with the given name."""
        stmt = select(Exercise.id).where(
            Exercise.user_id == user_id,
            func.lower(Exercise.name) == name.strip().lower(),
        )
        if exclude_exercise_id is not None:
            stmt = stmt.where(Exercise.id != exclude_exercise_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def create(
        self,
        exercise: Exercise,
        muscle_groups: list[ExerciseMuscleGroup],
    ) -> Exercise:
        """Persist a new custom exercise and its normalized muscle group mappings."""
        self._session.add(exercise)
        await self._session.flush()
        for mapping in muscle_groups:
            mapping.exercise_id = exercise.id
            self._session.add(mapping)
        await self._session.flush()
        loaded = await self.get_by_id(exercise.id)
        assert loaded is not None
        return loaded

    async def replace_muscle_groups(
        self,
        exercise: Exercise,
        muscle_groups: list[ExerciseMuscleGroup],
    ) -> None:
        """Replace all muscle mappings for an exercise cleanly."""
        exercise.muscle_groups.clear()
        await self._session.flush()
        for mapping in muscle_groups:
            mapping.exercise_id = exercise.id
            exercise.muscle_groups.append(mapping)
        await self._session.flush()

    async def delete(self, exercise: Exercise) -> None:
        """Delete a custom exercise."""
        await self._session.delete(exercise)
        await self._session.flush()
