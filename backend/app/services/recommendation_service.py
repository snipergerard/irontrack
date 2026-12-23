import uuid
from datetime import UTC, datetime
from decimal import Decimal

from app.domain.session_recommender import (
    ExerciseTargetPreset,
    RecommenderExercise,
    RecommenderSession,
    RecommenderSet,
    recommend_session,
)
from app.domain.volume import MuscleContribution
from app.models.enums import EquipmentType, MuscleGroup, MuscleRole, SetType
from app.repositories.exercise_repository import ExerciseRepository
from app.repositories.routine_repository import RoutineRepository
from app.repositories.workout_repository import WorkoutRepository
from app.schemas.recommendation import (
    MuscleRecoveryStatusResponse,
    RecommendedExerciseResponse,
    SessionRecommendationResponse,
    WarmupProtocolResponse,
    WarmupSetResponse,
)


class RecommendationService:
    """Application service orchestrating user-scoped data and the pure session recommender."""

    def __init__(
        self,
        exercise_repository: ExerciseRepository,
        workout_repository: WorkoutRepository,
        routine_repository: RoutineRepository,
    ) -> None:
        self._exercise_repository = exercise_repository
        self._workout_repository = workout_repository
        self._routine_repository = routine_repository

    async def recommend_today_session(
        self,
        *,
        user_id: uuid.UUID,
        available_minutes: int,
        weekly_set_target: Decimal,
        include_secondary: bool,
        focus_muscles: list[MuscleGroup] | None = None,
        now: datetime | None = None,
    ) -> SessionRecommendationResponse:
        """Build a personalized workout session strictly from user_id's data and visible catalog."""
        visible_exercises = await self._exercise_repository.list_visible(user_id=user_id)
        completed_sessions = await self._workout_repository.list_completed_sessions_with_muscles(
            user_id=user_id,
        )
        routine_exercises = await self._routine_repository.get_active_routine_exercises_for_user(
            user_id=user_id,
        )

        domain_catalog: list[RecommenderExercise] = []
        for ex in visible_exercises:
            primary = next(
                (
                    MuscleGroup(m.muscle_group)
                    for m in ex.muscle_groups
                    if m.role == MuscleRole.PRIMARY.value
                ),
                None,
            )
            if primary is None:
                continue
            secondaries = tuple(
                MuscleGroup(m.muscle_group)
                for m in ex.muscle_groups
                if m.role == MuscleRole.SECONDARY.value
            )
            contributions = tuple(
                MuscleContribution(
                    muscle_group=MuscleGroup(m.muscle_group),
                    volume_factor=m.volume_factor,
                )
                for m in ex.muscle_groups
            )
            domain_catalog.append(
                RecommenderExercise(
                    id=ex.id,
                    name=ex.name,
                    equipment=EquipmentType(ex.equipment),
                    is_compound=ex.is_compound,
                    primary_muscle=primary,
                    secondary_muscles=secondaries,
                    contributions=contributions,
                    default_increment_kg=ex.default_increment_kg,
                    default_rest_seconds=ex.default_rest_seconds,
                    form_cues=tuple(ex.form_cues),
                )
            )

        domain_sessions = [
            RecommenderSession(
                session_id=session.id,
                started_at=session.started_at,
                completed_at=session.completed_at,
                sets=tuple(
                    RecommenderSet(
                        exercise_id=ws.exercise_id,
                        set_type=SetType(ws.set_type),
                        weight_kg=ws.weight_kg,
                        reps=ws.reps,
                        rpe=ws.rpe,
                    )
                    for ws in session.sets
                ),
            )
            for session in completed_sessions
        ]

        presets: dict[uuid.UUID, ExerciseTargetPreset] = {}
        for item in routine_exercises:
            if item.exercise_id not in presets:
                presets[item.exercise_id] = ExerciseTargetPreset(
                    rep_range_min=item.rep_range_min,
                    rep_range_max=item.rep_range_max,
                    target_rpe=item.target_rpe,
                    progression_increment_kg=item.progression_increment_kg,
                )

        recommendation = recommend_session(
            now=now or datetime.now(UTC),
            available_minutes=available_minutes,
            weekly_set_target=weekly_set_target,
            include_secondary=include_secondary,
            catalog=domain_catalog,
            completed_sessions=domain_sessions,
            active_prescriptions=presets,
            focus_muscles=focus_muscles,
        )

        return SessionRecommendationResponse(
            is_cold_start=recommendation.is_cold_start,
            available_minutes=recommendation.available_minutes,
            estimated_duration_minutes=recommendation.estimated_duration_minutes,
            weekly_set_target=recommendation.weekly_set_target,
            include_secondary=recommendation.include_secondary,
            selected_muscle_groups=[
                MuscleRecoveryStatusResponse(
                    muscle_group=st.muscle_group,
                    hours_since_last_trained=st.hours_since_last_trained,
                    weekly_sets_completed=st.weekly_sets_completed,
                    weekly_sets_remaining=st.weekly_sets_remaining,
                    is_recovered=st.is_recovered,
                )
                for st in recommendation.selected_muscle_groups
            ],
            rationale=recommendation.rationale,
            recovery_warning=recommendation.recovery_warning,
            warmup_protocol=WarmupProtocolResponse(
                target_exercise_id=recommendation.warmup_protocol.target_exercise_id,
                target_exercise_name=recommendation.warmup_protocol.target_exercise_name,
                general_warmup_minutes=recommendation.warmup_protocol.general_warmup_minutes,
                general_guidance=recommendation.warmup_protocol.general_guidance,
                ramp_up_sets=[
                    WarmupSetResponse(
                        set_number=step.set_number,
                        percentage_of_working_weight=step.percentage_of_working_weight,
                        weight_kg=step.weight_kg,
                        reps=step.reps,
                        rest_seconds=step.rest_seconds,
                        note=step.note,
                    )
                    for step in recommendation.warmup_protocol.ramp_up_sets
                ],
            ),
            exercises=[
                RecommendedExerciseResponse(
                    order=ex.order,
                    exercise_id=ex.exercise_id,
                    exercise_name=ex.exercise_name,
                    equipment=ex.equipment,
                    is_compound=ex.is_compound,
                    primary_muscle=ex.primary_muscle,
                    recommended_sets=ex.recommended_sets,
                    target_rep_min=ex.target_rep_min,
                    target_rep_max=ex.target_rep_max,
                    target_rpe=ex.target_rpe,
                    recommended_weight_kg=ex.recommended_weight_kg,
                    progression_action=ex.progression_action,
                    progression_message=ex.progression_message,
                    deload_applied=ex.deload_applied,
                    deload_note=ex.deload_note,
                    default_rest_seconds=ex.default_rest_seconds,
                    form_cues=list(ex.form_cues),
                    selection_reason=ex.selection_reason,
                )
                for ex in recommendation.exercises
            ],
        )
