import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.domain.epley import calculate_epley_1rm, normalize_rpe
from app.models.enums import SetType
from app.models.workout import WorkoutSession, WorkoutSet
from app.repositories.exercise_repository import ExerciseRepository
from app.repositories.routine_repository import RoutineRepository
from app.repositories.workout_repository import WorkoutRepository
from app.schemas.workout import (
    PaginatedWorkoutListResponse,
    WorkoutCompleteRequest,
    WorkoutSessionResponse,
    WorkoutSetCreateRequest,
    WorkoutSetResponse,
    WorkoutSetUpdateRequest,
    WorkoutStartRequest,
)


def _to_set_response(workout_set: WorkoutSet) -> WorkoutSetResponse:
    derived_rir: Decimal | None = None
    if workout_set.rpe is not None:
        derived_rir = (Decimal("10.0") - workout_set.rpe).quantize(Decimal("0.1"))

    return WorkoutSetResponse(
        id=workout_set.id,
        session_id=workout_set.session_id,
        exercise_id=workout_set.exercise_id,
        exercise_name=workout_set.exercise.name,
        set_order=workout_set.set_order,
        set_type=SetType(workout_set.set_type),
        weight_kg=workout_set.weight_kg,
        reps=workout_set.reps,
        rpe=workout_set.rpe,
        rir=derived_rir,
        estimated_1rm=workout_set.estimated_1rm,
        created_at=workout_set.created_at,
    )


def _to_session_response(session: WorkoutSession) -> WorkoutSessionResponse:
    ordered_sets = sorted(session.sets, key=lambda item: (item.created_at, item.set_order))
    return WorkoutSessionResponse(
        id=session.id,
        user_id=session.user_id,
        routine_day_id=session.routine_day_id,
        title=session.title,
        started_at=session.started_at,
        completed_at=session.completed_at,
        notes=session.notes,
        sets=[_to_set_response(item) for item in ordered_sets],
        created_at=session.created_at,
    )


class WorkoutService:
    """Application service managing workout sessions, sets, and live e1RM calculation."""

    def __init__(
        self,
        session: AsyncSession,
        workout_repository: WorkoutRepository,
        routine_repository: RoutineRepository,
        exercise_repository: ExerciseRepository,
    ) -> None:
        self._session = session
        self._workout_repository = workout_repository
        self._routine_repository = routine_repository
        self._exercise_repository = exercise_repository

    async def start_session(
        self,
        user_id: uuid.UUID,
        payload: WorkoutStartRequest,
    ) -> WorkoutSessionResponse:
        """Start a new workout session from a user's routine day or as an ad-hoc workout."""
        resolved_title = payload.title.strip() if payload.title else None

        if payload.routine_day_id is not None:
            routine_day = await self._routine_repository.get_routine_day_for_user(
                payload.routine_day_id,
                user_id,
            )
            if routine_day is None:
                raise NotFoundError("Routine day not found.")
            if not resolved_title:
                resolved_title = routine_day.name

        if not resolved_title:
            resolved_title = "Freestyle Workout"

        workout_session = WorkoutSession(
            user_id=user_id,
            routine_day_id=payload.routine_day_id,
            title=resolved_title,
            started_at=payload.started_at or datetime.now(UTC),
            notes=payload.notes.strip() if payload.notes else None,
        )
        created = await self._workout_repository.create_session(workout_session)
        await self._session.commit()
        return _to_session_response(created)

    async def get_session(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
    ) -> WorkoutSessionResponse:
        """Retrieve a single workout session owned by user_id."""
        workout_session = await self._workout_repository.get_by_id_and_user(session_id, user_id)
        if workout_session is None:
            raise NotFoundError("Workout session not found.")
        return _to_session_response(workout_session)

    async def list_sessions(
        self,
        user_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedWorkoutListResponse:
        """List paginated workout sessions owned by user_id."""
        items, total = await self._workout_repository.list_paginated_for_user(
            user_id=user_id,
            limit=limit,
            offset=offset,
        )
        return PaginatedWorkoutListResponse(
            items=[_to_session_response(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def complete_session(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        payload: WorkoutCompleteRequest,
    ) -> WorkoutSessionResponse:
        """Mark a workout session as completed."""
        workout_session = await self._workout_repository.get_by_id_and_user(session_id, user_id)
        if workout_session is None:
            raise NotFoundError("Workout session not found.")

        completed_at = payload.completed_at or datetime.now(UTC)
        if completed_at < workout_session.started_at:
            raise ValidationDomainError(
                "completed_at cannot be earlier than started_at.",
                error_code="invalid_completion_time",
            )

        workout_session.completed_at = completed_at
        if payload.notes is not None:
            workout_session.notes = payload.notes.strip() or None

        await self._session.commit()
        reloaded = await self._workout_repository.get_by_id_and_user(session_id, user_id)
        assert reloaded is not None
        return _to_session_response(reloaded)

    async def delete_session(self, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        """Delete a workout session owned by user_id."""
        workout_session = await self._workout_repository.get_by_id_and_user(session_id, user_id)
        if workout_session is None:
            raise NotFoundError("Workout session not found.")
        await self._workout_repository.delete_session(workout_session)
        await self._session.commit()

    async def add_set(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        payload: WorkoutSetCreateRequest,
    ) -> WorkoutSetResponse:
        """Log a new set in a user-owned workout session and calculate Epley e1RM."""
        workout_session = await self._workout_repository.get_by_id_and_user(session_id, user_id)
        if workout_session is None:
            raise NotFoundError("Workout session not found.")

        visible = await self._exercise_repository.get_visible_by_ids(
            user_id,
            {payload.exercise_id},
        )
        if payload.exercise_id not in visible:
            raise NotFoundError("Exercise not found.")

        set_order = payload.set_order
        if set_order is None:
            set_order = await self._workout_repository.get_next_set_order(
                session_id,
                payload.exercise_id,
            )

        canonical_rpe = normalize_rpe(payload.rpe, payload.rir)
        estimated_1rm = calculate_epley_1rm(
            weight_kg=payload.weight_kg,
            reps=payload.reps,
            set_type=payload.set_type,
        )

        workout_set = WorkoutSet(
            session_id=session_id,
            exercise_id=payload.exercise_id,
            set_order=set_order,
            set_type=payload.set_type.value,
            weight_kg=payload.weight_kg,
            reps=payload.reps,
            rpe=canonical_rpe,
            estimated_1rm=estimated_1rm,
        )
        created = await self._workout_repository.add_set(workout_set)
        await self._session.commit()
        return _to_set_response(created)

    async def update_set(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        set_id: uuid.UUID,
        payload: WorkoutSetUpdateRequest,
    ) -> WorkoutSetResponse:
        """Edit an existing set in a user-owned session and recompute Epley e1RM."""
        workout_set = await self._workout_repository.get_set_for_user(session_id, set_id, user_id)
        if workout_set is None:
            raise NotFoundError("Workout set not found.")

        if payload.set_order is not None:
            workout_set.set_order = payload.set_order
        if payload.set_type is not None:
            workout_set.set_type = payload.set_type.value
        if payload.weight_kg is not None:
            workout_set.weight_kg = payload.weight_kg
        if payload.reps is not None:
            workout_set.reps = payload.reps

        if payload.clear_rpe:
            workout_set.rpe = None
        elif payload.rpe is not None or payload.rir is not None:
            workout_set.rpe = normalize_rpe(payload.rpe, payload.rir)

        workout_set.estimated_1rm = calculate_epley_1rm(
            weight_kg=workout_set.weight_kg,
            reps=workout_set.reps,
            set_type=SetType(workout_set.set_type),
        )

        await self._session.commit()
        reloaded = await self._workout_repository.get_set_for_user(session_id, set_id, user_id)
        assert reloaded is not None
        return _to_set_response(reloaded)

    async def delete_set(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        set_id: uuid.UUID,
    ) -> None:
        """Delete a logged set belonging to user_id."""
        workout_set = await self._workout_repository.get_set_for_user(session_id, set_id, user_id)
        if workout_set is None:
            raise NotFoundError("Workout set not found.")
        await self._workout_repository.delete_set(workout_set)
        await self._session.commit()
