import uuid
from decimal import Decimal

from pydantic import BaseModel

from app.domain.progression import ProgressionAction
from app.models.enums import EquipmentType, MuscleGroup


class MuscleRecoveryStatusResponse(BaseModel):
    """Recovery hours and weekly volume deficit for a recommended muscle group."""

    muscle_group: MuscleGroup
    hours_since_last_trained: float | None
    weekly_sets_completed: Decimal
    weekly_sets_remaining: Decimal
    is_recovered: bool


class WarmupSetResponse(BaseModel):
    """Single structured ramp-up warmup set."""

    set_number: int
    percentage_of_working_weight: int | None
    weight_kg: Decimal | None
    reps: int
    rest_seconds: int
    note: str


class WarmupProtocolResponse(BaseModel):
    """Structured warmup guide anchored to the first compound lift."""

    target_exercise_id: uuid.UUID | None
    target_exercise_name: str | None
    general_warmup_minutes: int
    general_guidance: str
    ramp_up_sets: list[WarmupSetResponse]


class RecommendedExerciseResponse(BaseModel):
    """Ordered exercise recommendation ready to start a mobile workout session."""

    order: int
    exercise_id: uuid.UUID
    exercise_name: str
    equipment: EquipmentType
    is_compound: bool
    primary_muscle: MuscleGroup
    recommended_sets: int
    target_rep_min: int
    target_rep_max: int
    target_rpe: Decimal
    recommended_weight_kg: Decimal | None
    progression_action: ProgressionAction
    progression_message: str
    deload_applied: bool
    deload_note: str | None
    default_rest_seconds: int
    form_cues: list[str]
    selection_reason: str


class SessionRecommendationResponse(BaseModel):
    """Complete 'What should I train today?' session plan response."""

    is_cold_start: bool
    available_minutes: int
    estimated_duration_minutes: int
    weekly_set_target: Decimal
    include_secondary: bool
    selected_muscle_groups: list[MuscleRecoveryStatusResponse]
    rationale: str
    recovery_warning: str | None
    warmup_protocol: WarmupProtocolResponse
    exercises: list[RecommendedExerciseResponse]
