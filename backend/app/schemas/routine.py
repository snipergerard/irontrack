import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class RoutineExerciseInput(BaseModel):
    """Prescribed exercise target inside a routine day."""

    exercise_id: uuid.UUID
    sort_order: int = Field(ge=1)
    target_sets: int = Field(ge=1, le=20)
    target_rep_min: int = Field(ge=1, le=100)
    target_rep_max: int = Field(ge=1, le=100)
    target_rpe: Decimal | None = Field(default=None, ge=Decimal("5.0"), le=Decimal("10.0"))
    rest_seconds: int = Field(default=120, ge=15, le=600)
    progression_increment_kg: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        le=Decimal("25.00"),
    )

    @model_validator(mode="after")
    def validate_rep_bounds(self) -> "RoutineExerciseInput":
        if self.target_rep_max < self.target_rep_min:
            raise ValueError("target_rep_max must be greater than or equal to target_rep_min.")
        return self


class RoutineDayInput(BaseModel):
    """Single ordered training day inside a routine (e.g., Push A, Upper A)."""

    name: str = Field(min_length=1, max_length=100)
    day_order: int = Field(ge=1)
    exercises: list[RoutineExerciseInput] = Field(default_factory=list)


class RoutineCreateRequest(BaseModel):
    """Payload to create a training routine with ordered days and exercises."""

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    days: list[RoutineDayInput] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_day_orders(self) -> "RoutineCreateRequest":
        orders = [day.day_order for day in self.days]
        if len(orders) != len(set(orders)):
            raise ValueError("Each routine day must have a unique day_order.")
        return self


class RoutineUpdateRequest(RoutineCreateRequest):
    """Payload to update a routine and replace its day/exercise structure."""


class RoutineExerciseResponse(BaseModel):
    """Serialized routine exercise prescription including exercise display info."""

    id: uuid.UUID
    exercise_id: uuid.UUID
    exercise_name: str
    is_compound: bool
    sort_order: int
    target_sets: int
    target_rep_min: int
    target_rep_max: int
    target_rpe: Decimal | None
    rest_seconds: int
    progression_increment_kg: Decimal


class RoutineDayResponse(BaseModel):
    """Serialized routine day with ordered exercises."""

    id: uuid.UUID
    name: str
    day_order: int
    exercises: list[RoutineExerciseResponse]


class RoutineResponse(BaseModel):
    """Serialized user training routine."""

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    days: list[RoutineDayResponse]
    created_at: datetime
    updated_at: datetime
