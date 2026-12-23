import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import SetType


class WorkoutStartRequest(BaseModel):
    """Payload to start a workout session from a routine day or ad-hoc."""

    routine_day_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    started_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class WorkoutCompleteRequest(BaseModel):
    """Payload to finalize a workout session."""

    completed_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class WorkoutSetCreateRequest(BaseModel):
    """Payload to log a single performed set; accepts either RPE (1-10) or RIR (0-9)."""

    exercise_id: uuid.UUID
    set_order: int | None = Field(default=None, ge=1)
    set_type: SetType = SetType.WORKING
    weight_kg: Decimal = Field(ge=Decimal("0"), le=Decimal("1000.00"))
    reps: int = Field(ge=0, le=100)
    rpe: Decimal | None = Field(default=None, ge=Decimal("1.0"), le=Decimal("10.0"))
    rir: Decimal | None = Field(default=None, ge=Decimal("0.0"), le=Decimal("9.0"))

    @model_validator(mode="after")
    def validate_rpe_or_rir(self) -> "WorkoutSetCreateRequest":
        if self.rpe is not None and self.rir is not None:
            raise ValueError("Provide either rpe or rir, not both simultaneously.")
        return self


class WorkoutSetUpdateRequest(BaseModel):
    """Payload to update an existing logged set."""

    set_order: int | None = Field(default=None, ge=1)
    set_type: SetType | None = None
    weight_kg: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1000.00"))
    reps: int | None = Field(default=None, ge=0, le=100)
    rpe: Decimal | None = Field(default=None, ge=Decimal("1.0"), le=Decimal("10.0"))
    rir: Decimal | None = Field(default=None, ge=Decimal("0.0"), le=Decimal("9.0"))
    clear_rpe: bool = False

    @model_validator(mode="after")
    def validate_rpe_or_rir(self) -> "WorkoutSetUpdateRequest":
        if self.rpe is not None and self.rir is not None:
            raise ValueError("Provide either rpe or rir, not both simultaneously.")
        return self


class WorkoutSetResponse(BaseModel):
    """Serialized logged set with canonical RPE, derived RIR, and Epley e1RM."""

    id: uuid.UUID
    session_id: uuid.UUID
    exercise_id: uuid.UUID
    exercise_name: str
    set_order: int
    set_type: SetType
    weight_kg: Decimal
    reps: int
    rpe: Decimal | None
    rir: Decimal | None
    estimated_1rm: Decimal
    created_at: datetime


class WorkoutSessionResponse(BaseModel):
    """Serialized workout session with all logged sets."""

    id: uuid.UUID
    user_id: uuid.UUID
    routine_day_id: uuid.UUID | None
    title: str
    started_at: datetime
    completed_at: datetime | None
    notes: str | None
    sets: list[WorkoutSetResponse]
    created_at: datetime


class PaginatedWorkoutListResponse(BaseModel):
    """Paginated workout session history response."""

    items: list[WorkoutSessionResponse]
    total: int
    limit: int
    offset: int
