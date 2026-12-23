import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import EquipmentType, MuscleGroup, MuscleRole


def _clean_form_cues(cues: list[str]) -> list[str]:
    cleaned = [cue.strip() for cue in cues if cue.strip()]
    if len(cleaned) > 10:
        raise ValueError("A maximum of 10 form cues is allowed per exercise.")
    return cleaned


class ExerciseMuscleResponse(BaseModel):
    """Muscle group assignment and effective volume weight for an exercise."""

    model_config = ConfigDict(from_attributes=True)

    muscle_group: MuscleGroup
    role: MuscleRole
    volume_factor: Decimal


class ExerciseCreateRequest(BaseModel):
    """Payload to create a user-owned custom exercise."""

    name: str = Field(min_length=2, max_length=120)
    equipment: EquipmentType
    is_compound: bool = False
    default_increment_kg: Decimal = Field(
        default=Decimal("2.50"),
        gt=Decimal("0"),
        le=Decimal("25.00"),
    )
    default_rest_seconds: int = Field(default=90, ge=30, le=300)
    form_cues: list[str] = Field(default_factory=list)
    primary_muscle: MuscleGroup
    secondary_muscles: list[MuscleGroup] = Field(default_factory=list)

    @field_validator("form_cues")
    @classmethod
    def sanitize_form_cues(cls, value: list[str]) -> list[str]:
        return _clean_form_cues(value)

    @model_validator(mode="after")
    def validate_unique_secondary_muscles(self) -> "ExerciseCreateRequest":
        deduped = list(dict.fromkeys(self.secondary_muscles))
        self.secondary_muscles = [m for m in deduped if m != self.primary_muscle]
        return self


class ExerciseUpdateRequest(BaseModel):
    """Payload to partially update a user-owned custom exercise."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    equipment: EquipmentType | None = None
    is_compound: bool | None = None
    default_increment_kg: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        le=Decimal("25.00"),
    )
    default_rest_seconds: int | None = Field(default=None, ge=30, le=300)
    form_cues: list[str] | None = None
    primary_muscle: MuscleGroup | None = None
    secondary_muscles: list[MuscleGroup] | None = None

    @field_validator("form_cues")
    @classmethod
    def sanitize_form_cues(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_form_cues(value)


class ExerciseResponse(BaseModel):
    """Serialized exercise with ownership flag, coaching cues, rest default, and muscle map."""

    id: uuid.UUID
    user_id: uuid.UUID | None
    is_global: bool
    name: str
    equipment: EquipmentType
    is_compound: bool
    default_increment_kg: Decimal
    default_rest_seconds: int
    form_cues: list[str]
    muscle_groups: list[ExerciseMuscleResponse]
    created_at: datetime
