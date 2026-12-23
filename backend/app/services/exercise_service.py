import uuid
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.enums import EquipmentType, MuscleGroup, MuscleRole
from app.models.exercise import Exercise, ExerciseMuscleGroup
from app.repositories.exercise_repository import ExerciseRepository
from app.schemas.exercise import (
    ExerciseCreateRequest,
    ExerciseMuscleResponse,
    ExerciseResponse,
    ExerciseUpdateRequest,
)


def _to_exercise_response(exercise: Exercise) -> ExerciseResponse:
    sorted_muscles = sorted(
        exercise.muscle_groups,
        key=lambda item: (0 if item.role == MuscleRole.PRIMARY.value else 1, item.muscle_group),
    )
    return ExerciseResponse(
        id=exercise.id,
        user_id=exercise.user_id,
        is_global=exercise.user_id is None,
        name=exercise.name,
        equipment=EquipmentType(exercise.equipment),
        is_compound=exercise.is_compound,
        default_increment_kg=exercise.default_increment_kg,
        default_rest_seconds=exercise.default_rest_seconds,
        form_cues=list(exercise.form_cues),
        muscle_groups=[
            ExerciseMuscleResponse(
                muscle_group=MuscleGroup(item.muscle_group),
                role=MuscleRole(item.role),
                volume_factor=item.volume_factor,
            )
            for item in sorted_muscles
        ],
        created_at=exercise.created_at,
    )


def _build_muscle_mappings(
    primary_muscle: MuscleGroup,
    secondary_muscles: list[MuscleGroup],
) -> list[ExerciseMuscleGroup]:
    mappings = [
        ExerciseMuscleGroup(
            muscle_group=primary_muscle.value,
            role=MuscleRole.PRIMARY.value,
            volume_factor=Decimal("1.00"),
        )
    ]
    seen: set[MuscleGroup] = {primary_muscle}
    for secondary in secondary_muscles:
        if secondary not in seen:
            seen.add(secondary)
            mappings.append(
                ExerciseMuscleGroup(
                    muscle_group=secondary.value,
                    role=MuscleRole.SECONDARY.value,
                    volume_factor=Decimal("0.50"),
                )
            )
    return mappings


class ExerciseService:
    """Application service for browsing global exercises and managing user custom exercises."""

    def __init__(
        self,
        session: AsyncSession,
        exercise_repository: ExerciseRepository,
    ) -> None:
        self._session = session
        self._exercise_repository = exercise_repository

    async def list_exercises(
        self,
        user_id: uuid.UUID,
        muscle_group: MuscleGroup | None = None,
        search: str | None = None,
    ) -> list[ExerciseResponse]:
        """List all global catalog exercises plus custom exercises owned by user_id."""
        rows = await self._exercise_repository.list_visible(
            user_id=user_id,
            muscle_group=muscle_group,
            search=search,
        )
        return [_to_exercise_response(row) for row in rows]

    async def get_exercise(self, user_id: uuid.UUID, exercise_id: uuid.UUID) -> ExerciseResponse:
        """Retrieve a visible exercise (global or owned by user_id)."""
        exercise = await self._exercise_repository.get_by_id(exercise_id)
        if exercise is None or (exercise.user_id is not None and exercise.user_id != user_id):
            raise NotFoundError("Exercise not found.")
        return _to_exercise_response(exercise)

    async def create_custom_exercise(
        self,
        user_id: uuid.UUID,
        payload: ExerciseCreateRequest,
    ) -> ExerciseResponse:
        """Create a custom exercise scoped exclusively to user_id."""
        cleaned_name = payload.name.strip()
        if await self._exercise_repository.exists_user_exercise_name(user_id, cleaned_name):
            raise ConflictError(
                "You already have a custom exercise with this name.",
                error_code="exercise_already_exists",
            )

        exercise = Exercise(
            user_id=user_id,
            name=cleaned_name,
            equipment=payload.equipment.value,
            is_compound=payload.is_compound,
            default_increment_kg=payload.default_increment_kg,
            default_rest_seconds=payload.default_rest_seconds,
            form_cues=list(payload.form_cues),
        )
        mappings = _build_muscle_mappings(payload.primary_muscle, payload.secondary_muscles)
        created = await self._exercise_repository.create(exercise, mappings)
        await self._session.commit()
        return _to_exercise_response(created)

    async def update_custom_exercise(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
        payload: ExerciseUpdateRequest,
    ) -> ExerciseResponse:
        """Update a custom exercise owned by user_id; global exercises are protected (403)."""
        exercise = await self._exercise_repository.get_by_id(exercise_id)
        if exercise is None:
            raise NotFoundError("Exercise not found.")
        if exercise.user_id is None:
            raise ForbiddenError("Global catalog exercises cannot be modified.")
        if exercise.user_id != user_id:
            raise NotFoundError("Exercise not found.")

        if payload.name is not None:
            cleaned_name = payload.name.strip()
            if await self._exercise_repository.exists_user_exercise_name(
                user_id,
                cleaned_name,
                exclude_exercise_id=exercise.id,
            ):
                raise ConflictError(
                    "You already have a custom exercise with this name.",
                    error_code="exercise_already_exists",
                )
            exercise.name = cleaned_name

        if payload.equipment is not None:
            exercise.equipment = payload.equipment.value
        if payload.is_compound is not None:
            exercise.is_compound = payload.is_compound
        if payload.default_increment_kg is not None:
            exercise.default_increment_kg = payload.default_increment_kg
        if payload.default_rest_seconds is not None:
            exercise.default_rest_seconds = payload.default_rest_seconds
        if payload.form_cues is not None:
            exercise.form_cues = list(payload.form_cues)

        if payload.primary_muscle is not None or payload.secondary_muscles is not None:
            current_primary = next(
                (
                    MuscleGroup(m.muscle_group)
                    for m in exercise.muscle_groups
                    if m.role == MuscleRole.PRIMARY.value
                ),
                None,
            )
            current_secondary = [
                MuscleGroup(m.muscle_group)
                for m in exercise.muscle_groups
                if m.role == MuscleRole.SECONDARY.value
            ]
            resolved_primary = payload.primary_muscle or current_primary
            assert resolved_primary is not None
            resolved_secondary = (
                payload.secondary_muscles
                if payload.secondary_muscles is not None
                else current_secondary
            )
            mappings = _build_muscle_mappings(resolved_primary, resolved_secondary)
            await self._exercise_repository.replace_muscle_groups(exercise, mappings)

        await self._session.commit()
        reloaded = await self._exercise_repository.get_by_id(exercise.id)
        assert reloaded is not None
        return _to_exercise_response(reloaded)

    async def delete_custom_exercise(self, user_id: uuid.UUID, exercise_id: uuid.UUID) -> None:
        """Delete a user-owned custom exercise; global exercises are protected (403)."""
        exercise = await self._exercise_repository.get_by_id(exercise_id)
        if exercise is None:
            raise NotFoundError("Exercise not found.")
        if exercise.user_id is None:
            raise ForbiddenError("Global catalog exercises cannot be deleted.")
        if exercise.user_id != user_id:
            raise NotFoundError("Exercise not found.")

        try:
            await self._exercise_repository.delete(exercise)
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError(
                "Exercise cannot be deleted because it is referenced by routines or workout sets.",
                error_code="exercise_in_use",
            ) from exc
