import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.exercise import Exercise
from app.models.routine import Routine, RoutineDay, RoutineExercise
from app.repositories.exercise_repository import ExerciseRepository
from app.repositories.routine_repository import RoutineRepository
from app.schemas.routine import (
    RoutineCreateRequest,
    RoutineDayInput,
    RoutineDayResponse,
    RoutineExerciseResponse,
    RoutineResponse,
    RoutineUpdateRequest,
)


def _to_routine_response(routine: Routine) -> RoutineResponse:
    ordered_days = sorted(routine.days, key=lambda d: d.day_order)
    return RoutineResponse(
        id=routine.id,
        user_id=routine.user_id,
        name=routine.name,
        description=routine.description,
        is_active=routine.is_active,
        days=[
            RoutineDayResponse(
                id=day.id,
                name=day.name,
                day_order=day.day_order,
                exercises=[
                    RoutineExerciseResponse(
                        id=item.id,
                        exercise_id=item.exercise_id,
                        exercise_name=item.exercise.name,
                        is_compound=item.exercise.is_compound,
                        sort_order=item.sort_order,
                        target_sets=item.target_sets,
                        target_rep_min=item.rep_range_min,
                        target_rep_max=item.rep_range_max,
                        target_rpe=item.target_rpe,
                        rest_seconds=item.rest_seconds,
                        progression_increment_kg=item.progression_increment_kg,
                    )
                    for item in sorted(day.exercises, key=lambda ex: ex.sort_order)
                ],
            )
            for day in ordered_days
        ],
        created_at=routine.created_at,
        updated_at=routine.updated_at,
    )


class RoutineService:
    """Application service for CRUD operations on user-owned training routines."""

    def __init__(
        self,
        session: AsyncSession,
        routine_repository: RoutineRepository,
        exercise_repository: ExerciseRepository,
    ) -> None:
        self._session = session
        self._routine_repository = routine_repository
        self._exercise_repository = exercise_repository

    async def list_routines(self, user_id: uuid.UUID) -> list[RoutineResponse]:
        """List all routines belonging to user_id."""
        routines = await self._routine_repository.list_by_user(user_id)
        return [_to_routine_response(item) for item in routines]

    async def get_routine(self, user_id: uuid.UUID, routine_id: uuid.UUID) -> RoutineResponse:
        """Fetch a single routine owned by user_id."""
        routine = await self._routine_repository.get_by_id_and_user(routine_id, user_id)
        if routine is None:
            raise NotFoundError("Routine not found.")
        return _to_routine_response(routine)

    async def create_routine(
        self,
        user_id: uuid.UUID,
        payload: RoutineCreateRequest,
    ) -> RoutineResponse:
        """Create a routine with ordered days and prescribed exercises."""
        visible_exercises = await self._validate_and_load_exercises(user_id, payload.days)

        routine = Routine(
            user_id=user_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            is_active=payload.is_active,
            days=self._build_days(payload.days, visible_exercises),
        )
        created = await self._routine_repository.create(routine)
        await self._session.commit()
        return _to_routine_response(created)

    async def update_routine(
        self,
        user_id: uuid.UUID,
        routine_id: uuid.UUID,
        payload: RoutineUpdateRequest,
    ) -> RoutineResponse:
        """Replace a routine's metadata, days, and ordered exercises atomically."""
        routine = await self._routine_repository.get_by_id_and_user(routine_id, user_id)
        if routine is None:
            raise NotFoundError("Routine not found.")

        visible_exercises = await self._validate_and_load_exercises(user_id, payload.days)

        routine.name = payload.name.strip()
        routine.description = payload.description.strip() if payload.description else None
        routine.is_active = payload.is_active

        routine.days.clear()
        await self._session.flush()
        routine.days.extend(self._build_days(payload.days, visible_exercises))
        await self._session.flush()
        await self._session.commit()

        reloaded = await self._routine_repository.get_by_id_and_user(routine_id, user_id)
        assert reloaded is not None
        return _to_routine_response(reloaded)

    async def delete_routine(self, user_id: uuid.UUID, routine_id: uuid.UUID) -> None:
        """Delete a routine owned by user_id."""
        routine = await self._routine_repository.get_by_id_and_user(routine_id, user_id)
        if routine is None:
            raise NotFoundError("Routine not found.")
        await self._routine_repository.delete(routine)
        await self._session.commit()

    async def _validate_and_load_exercises(
        self,
        user_id: uuid.UUID,
        days: list[RoutineDayInput],
    ) -> dict[uuid.UUID, Exercise]:
        exercise_ids = {item.exercise_id for day in days for item in day.exercises}
        visible = await self._exercise_repository.get_visible_by_ids(user_id, exercise_ids)
        missing = exercise_ids - set(visible.keys())
        if missing:
            raise NotFoundError("One or more referenced exercises were not found.")
        return visible

    def _build_days(
        self,
        day_inputs: list[RoutineDayInput],
        visible_exercises: dict[uuid.UUID, Exercise],
    ) -> list[RoutineDay]:
        days: list[RoutineDay] = []
        for day_input in sorted(day_inputs, key=lambda d: d.day_order):
            day = RoutineDay(
                name=day_input.name.strip(),
                day_order=day_input.day_order,
                exercises=[
                    RoutineExercise(
                        exercise_id=ex.exercise_id,
                        sort_order=ex.sort_order,
                        target_sets=ex.target_sets,
                        rep_range_min=ex.target_rep_min,
                        rep_range_max=ex.target_rep_max,
                        target_rpe=ex.target_rpe,
                        rest_seconds=ex.rest_seconds,
                        progression_increment_kg=(
                            ex.progression_increment_kg
                            if ex.progression_increment_kg is not None
                            else visible_exercises[ex.exercise_id].default_increment_kg
                        ),
                    )
                    for ex in sorted(day_input.exercises, key=lambda item: item.sort_order)
                ],
            )
            days.append(day)
        return days
