import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.domain.bodyweight import BodyweightEntry, compute_bodyweight_trend
from app.domain.epley import calculate_epley_1rm
from app.domain.progression import (
    SessionPerformance,
    SetPerformance,
    recommend_double_progression,
)
from app.domain.stagnation import SessionE1RMPoint, detect_stagnation
from app.domain.volume import (
    MuscleContribution,
    VolumeSetInput,
    compute_weekly_effective_volume,
    iso_week_start,
)
from app.models.enums import MuscleGroup, MuscleRole, SetType
from app.models.exercise import Exercise
from app.models.routine import RoutineExercise
from app.models.workout import WorkoutSession
from app.repositories.bodyweight_repository import BodyweightRepository
from app.repositories.exercise_repository import ExerciseRepository
from app.repositories.routine_repository import RoutineRepository
from app.repositories.workout_repository import WorkoutRepository
from app.schemas.analytics import (
    AnalyticsRecommendationsResponse,
    BodyweightTrendPointResponse,
    BodyweightTrendResponse,
    E1RMHistoryResponse,
    E1RMPointResponse,
    ExerciseProgressionResponse,
    StagnationAlertResponse,
    WeeklyVolumeEntryResponse,
    WeeklyVolumeResponse,
)


def _extract_primary_muscle(exercise: Exercise) -> MuscleGroup | None:
    for mapping in exercise.muscle_groups:
        if mapping.role == MuscleRole.PRIMARY.value:
            return MuscleGroup(mapping.muscle_group)
    return None


def _default_rep_range(is_compound: bool) -> tuple[int, int]:
    return (5, 8) if is_compound else (8, 12)


class AnalyticsService:
    """Application service orchestrating repositories and pure domain engines for analytics."""

    def __init__(
        self,
        workout_repository: WorkoutRepository,
        exercise_repository: ExerciseRepository,
        routine_repository: RoutineRepository,
        bodyweight_repository: BodyweightRepository,
    ) -> None:
        self._workout_repository = workout_repository
        self._exercise_repository = exercise_repository
        self._routine_repository = routine_repository
        self._bodyweight_repository = bodyweight_repository

    async def get_e1rm_history(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
    ) -> E1RMHistoryResponse:
        """Return session-by-session best estimated 1RM progression for a visible exercise."""
        exercise = await self._get_visible_exercise_or_404(user_id, exercise_id)
        sessions = await self._workout_repository.list_completed_sessions_for_exercise(
            user_id=user_id,
            exercise_id=exercise_id,
        )

        points: list[E1RMPointResponse] = []
        for session in sessions:
            best_e1rm = Decimal("0.00")
            top_weight = Decimal("0.00")
            top_reps = 0

            for ws in session.sets:
                if ws.exercise_id != exercise_id:
                    continue
                set_type = SetType(ws.set_type)
                if set_type == SetType.WARMUP:
                    continue
                e1rm = calculate_epley_1rm(ws.weight_kg, ws.reps, set_type)
                if e1rm > best_e1rm:
                    best_e1rm = e1rm
                    top_weight = ws.weight_kg
                    top_reps = ws.reps

            if best_e1rm > Decimal("0.00"):
                points.append(
                    E1RMPointResponse(
                        session_id=session.id,
                        session_date=session.started_at.date(),
                        best_e1rm_kg=best_e1rm,
                        top_weight_kg=top_weight,
                        top_reps=top_reps,
                    )
                )

        return E1RMHistoryResponse(
            exercise_id=exercise.id,
            exercise_name=exercise.name,
            is_compound=exercise.is_compound,
            points=points,
        )

    async def get_weekly_volume(
        self,
        user_id: uuid.UUID,
        include_secondary: bool = True,
        weeks: int = 8,
    ) -> WeeklyVolumeResponse:
        """Compute weekly effective sets per muscle group across recent calendar weeks."""
        current_week_monday = iso_week_start(datetime.now(UTC).date())
        since_date = current_week_monday - timedelta(weeks=max(weeks - 1, 0))
        since_dt = datetime(
            since_date.year,
            since_date.month,
            since_date.day,
            tzinfo=UTC,
        )

        sessions = await self._workout_repository.list_completed_sessions_with_muscles(
            user_id=user_id,
            since=since_dt,
        )

        inputs: list[VolumeSetInput] = []
        for session in sessions:
            session_day = session.started_at.date()
            for ws in session.sets:
                contributions = tuple(
                    MuscleContribution(
                        muscle_group=MuscleGroup(mapping.muscle_group),
                        volume_factor=mapping.volume_factor,
                    )
                    for mapping in ws.exercise.muscle_groups
                )
                inputs.append(
                    VolumeSetInput(
                        session_date=session_day,
                        set_type=SetType(ws.set_type),
                        contributions=contributions,
                    )
                )

        aggregated = compute_weekly_effective_volume(
            inputs,
            include_secondary=include_secondary,
        )
        return WeeklyVolumeResponse(
            include_secondary=include_secondary,
            weeks=[
                WeeklyVolumeEntryResponse(
                    week_start=item.week_start,
                    total_effective_sets=item.total_effective_sets,
                    muscle_sets={
                        muscle.value: volume for muscle, volume in item.muscle_sets.items()
                    },
                )
                for item in aggregated
            ],
        )

    async def get_bodyweight_trend(
        self,
        user_id: uuid.UUID,
        days: int = 90,
    ) -> BodyweightTrendResponse:
        """Compute calendar 7-day rolling bodyweight average and net weekly change."""
        today = datetime.now(UTC).date()
        display_start = today - timedelta(days=days)
        query_start = display_start - timedelta(days=7)

        logs = await self._bodyweight_repository.list_for_user(
            user_id=user_id,
            start_date=query_start,
        )
        domain_entries = [
            BodyweightEntry(logged_date=row.logged_date, weight_kg=row.weight_kg)
            for row in logs
        ]
        summary = compute_bodyweight_trend(domain_entries)
        visible_points = [
            BodyweightTrendPointResponse(
                logged_date=point.logged_date,
                weight_kg=point.weight_kg,
                rolling_avg_7d=point.rolling_avg_7d,
                window_sample_count=point.window_sample_count,
            )
            for point in summary.points
            if point.logged_date >= display_start
        ]

        return BodyweightTrendResponse(
            latest_weight_kg=summary.latest_weight_kg,
            latest_rolling_avg_7d=summary.latest_rolling_avg_7d,
            net_weekly_change_kg=summary.net_weekly_change_kg,
            points=visible_points,
        )

    async def get_exercise_progression(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
        target_rep_min: int | None = None,
        target_rep_max: int | None = None,
    ) -> ExerciseProgressionResponse:
        """Compute next-session double-progression guidance for a single exercise."""
        exercise = await self._get_visible_exercise_or_404(user_id, exercise_id)
        active_prescriptions = await self._routine_repository.get_active_routine_exercises_for_user(
            user_id
        )
        prescription = next(
            (item for item in active_prescriptions if item.exercise_id == exercise_id),
            None,
        )

        sessions = await self._workout_repository.list_completed_sessions_for_exercise(
            user_id=user_id,
            exercise_id=exercise_id,
        )
        return self._build_progression_response(
            exercise=exercise,
            sessions=sessions,
            prescription=prescription,
            explicit_rep_min=target_rep_min,
            explicit_rep_max=target_rep_max,
        )

    async def get_recommendations_summary(
        self,
        user_id: uuid.UUID,
    ) -> AnalyticsRecommendationsResponse:
        """Build dashboard summary of active progression targets and stagnation alerts."""
        active_prescriptions = await self._routine_repository.get_active_routine_exercises_for_user(
            user_id
        )
        prescription_by_exercise: dict[uuid.UUID, RoutineExercise] = {}
        exercises_by_id: dict[uuid.UUID, Exercise] = {}

        for item in active_prescriptions:
            if item.exercise_id not in prescription_by_exercise:
                prescription_by_exercise[item.exercise_id] = item
                exercises_by_id[item.exercise_id] = item.exercise

        all_completed = await self._workout_repository.list_completed_sessions_with_muscles(
            user_id=user_id,
        )
        sessions_by_exercise: dict[uuid.UUID, list[WorkoutSession]] = defaultdict(list)

        for session in all_completed:
            seen_in_session: set[uuid.UUID] = set()
            for ws in session.sets:
                if ws.exercise_id not in seen_in_session:
                    seen_in_session.add(ws.exercise_id)
                    sessions_by_exercise[ws.exercise_id].append(session)
                    if ws.exercise_id not in exercises_by_id:
                        exercises_by_id[ws.exercise_id] = ws.exercise

        progressions: list[ExerciseProgressionResponse] = []
        stagnation_alerts: list[StagnationAlertResponse] = []

        for exercise_id, exercise in sorted(
            exercises_by_id.items(),
            key=lambda pair: pair[1].name,
        ):
            ex_sessions = sessions_by_exercise.get(exercise_id, [])
            prescription = prescription_by_exercise.get(exercise_id)

            progressions.append(
                self._build_progression_response(
                    exercise=exercise,
                    sessions=ex_sessions,
                    prescription=prescription,
                )
            )

            if exercise.is_compound and ex_sessions:
                e1rm_points = self._extract_session_e1rm_points(exercise_id, ex_sessions)
                assessment = detect_stagnation(
                    exercise_id=exercise.id,
                    exercise_name=exercise.name,
                    is_compound=exercise.is_compound,
                    sessions=e1rm_points,
                )
                if assessment.plateau_detected:
                    stagnation_alerts.append(
                        StagnationAlertResponse(
                            exercise_id=assessment.exercise_id,
                            exercise_name=assessment.exercise_name,
                            plateau_detected=assessment.plateau_detected,
                            consecutive_stagnant_weeks=assessment.consecutive_stagnant_weeks,
                            baseline_e1rm_kg=assessment.baseline_e1rm_kg,
                            latest_e1rm_kg=assessment.latest_e1rm_kg,
                            deload_suggestion=assessment.deload_suggestion,
                        )
                    )

        return AnalyticsRecommendationsResponse(
            progressions=progressions,
            stagnation_alerts=stagnation_alerts,
        )

    async def _get_visible_exercise_or_404(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
    ) -> Exercise:
        exercise = await self._exercise_repository.get_by_id(exercise_id)
        if exercise is None or (exercise.user_id is not None and exercise.user_id != user_id):
            raise NotFoundError("Exercise not found.")
        return exercise

    def _extract_session_e1rm_points(
        self,
        exercise_id: uuid.UUID,
        sessions: list[WorkoutSession],
    ) -> list[SessionE1RMPoint]:
        points: list[SessionE1RMPoint] = []
        for session in sessions:
            best = Decimal("0.00")
            for ws in session.sets:
                if ws.exercise_id != exercise_id:
                    continue
                e1rm = calculate_epley_1rm(ws.weight_kg, ws.reps, SetType(ws.set_type))
                if e1rm > best:
                    best = e1rm
            if best > Decimal("0.00"):
                points.append(
                    SessionE1RMPoint(
                        session_id=session.id,
                        session_date=session.started_at.date(),
                        best_e1rm_kg=best,
                    )
                )
        return points

    def _build_progression_response(
        self,
        exercise: Exercise,
        sessions: list[WorkoutSession],
        prescription: RoutineExercise | None,
        explicit_rep_min: int | None = None,
        explicit_rep_max: int | None = None,
    ) -> ExerciseProgressionResponse:
        default_min, default_max = _default_rep_range(exercise.is_compound)
        rep_min = (
            explicit_rep_min
            if explicit_rep_min is not None
            else (prescription.rep_range_min if prescription is not None else default_min)
        )
        rep_max = (
            explicit_rep_max
            if explicit_rep_max is not None
            else (prescription.rep_range_max if prescription is not None else default_max)
        )
        if rep_max < rep_min:
            raise ValidationDomainError(
                "target_rep_max must be greater than or equal to target_rep_min.",
                error_code="invalid_rep_range",
            )

        primary_muscle = _extract_primary_muscle(exercise)
        override_inc = (
            prescription.progression_increment_kg
            if prescription is not None
            else exercise.default_increment_kg
        )

        performances: list[SessionPerformance] = []
        for session in sessions:
            ex_sets = tuple(
                SetPerformance(
                    weight_kg=ws.weight_kg,
                    reps=ws.reps,
                    rpe=ws.rpe,
                    set_type=SetType(ws.set_type),
                )
                for ws in session.sets
                if ws.exercise_id == exercise.id
            )
            if ex_sets:
                performances.append(
                    SessionPerformance(
                        session_date=session.started_at.date(),
                        sets=ex_sets,
                    )
                )

        rec = recommend_double_progression(
            recent_sessions=performances,
            target_rep_min=rep_min,
            target_rep_max=rep_max,
            is_compound=exercise.is_compound,
            primary_muscle=primary_muscle,
            override_increment_kg=override_inc,
        )

        return ExerciseProgressionResponse(
            exercise_id=exercise.id,
            exercise_name=exercise.name,
            is_compound=exercise.is_compound,
            target_rep_min=rep_min,
            target_rep_max=rep_max,
            action=rec.action,
            recommended_weight_kg=rec.recommended_weight_kg,
            recommended_rep_target=rec.recommended_rep_target,
            load_delta_kg=rec.load_delta_kg,
            sessions_analyzed=rec.sessions_analyzed,
            latest_weight_kg=rec.latest_weight_kg,
            latest_avg_reps=rec.latest_avg_reps,
            latest_avg_rpe=rec.latest_avg_rpe,
            message=rec.message,
        )
