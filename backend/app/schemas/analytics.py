import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.domain.progression import ProgressionAction


class E1RMPointResponse(BaseModel):
    """Single session data point for Recharts e1RM evolution chart."""

    session_id: uuid.UUID
    session_date: date
    best_e1rm_kg: Decimal
    top_weight_kg: Decimal
    top_reps: int


class E1RMHistoryResponse(BaseModel):
    """Time series of best estimated 1RM per session for a specific exercise."""

    exercise_id: uuid.UUID
    exercise_name: str
    is_compound: bool
    points: list[E1RMPointResponse]


class WeeklyVolumeEntryResponse(BaseModel):
    """Weekly effective volume breakdown per muscle group (Recharts-ready)."""

    week_start: date
    total_effective_sets: Decimal
    muscle_sets: dict[str, Decimal]


class WeeklyVolumeResponse(BaseModel):
    """Weekly effective volume series with secondary-muscle toggle state."""

    include_secondary: bool
    weeks: list[WeeklyVolumeEntryResponse]


class BodyweightTrendPointResponse(BaseModel):
    """Single bodyweight point with 7-day calendar rolling average (Recharts-ready)."""

    logged_date: date
    weight_kg: Decimal
    rolling_avg_7d: Decimal
    window_sample_count: int


class BodyweightTrendResponse(BaseModel):
    """Bodyweight trend series paired with latest summary and net weekly delta."""

    latest_weight_kg: Decimal | None
    latest_rolling_avg_7d: Decimal | None
    net_weekly_change_kg: Decimal | None
    points: list[BodyweightTrendPointResponse]


class ExerciseProgressionResponse(BaseModel):
    """Next-session double-progression recommendation for a single exercise."""

    exercise_id: uuid.UUID
    exercise_name: str
    is_compound: bool
    target_rep_min: int
    target_rep_max: int
    action: ProgressionAction
    recommended_weight_kg: Decimal | None
    recommended_rep_target: int | None
    load_delta_kg: Decimal | None
    sessions_analyzed: int
    latest_weight_kg: Decimal | None
    latest_avg_reps: Decimal | None
    latest_avg_rpe: Decimal | None
    message: str


class StagnationAlertResponse(BaseModel):
    """Plateau / deload alert generated for a compound exercise."""

    exercise_id: uuid.UUID
    exercise_name: str
    plateau_detected: bool
    consecutive_stagnant_weeks: int
    baseline_e1rm_kg: Decimal | None
    latest_e1rm_kg: Decimal | None
    deload_suggestion: str | None


class AnalyticsRecommendationsResponse(BaseModel):
    """Dashboard summary combining active progression targets and stagnation alerts."""

    progressions: list[ExerciseProgressionResponse]
    stagnation_alerts: list[StagnationAlertResponse]
