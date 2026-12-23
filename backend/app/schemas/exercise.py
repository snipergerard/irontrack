import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import EquipmentType, MuscleGroup, MuscleRole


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
    primary_muscle: MuscleGroup
    secondary_muscles: list[MuscleGroup] = Field(default_factory=list)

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
    default_increment_kg: Decimal | None = Field(default=None, gt=Decimal("0"), le=Decimal("25.00"))
    primary_muscle: MuscleGroup | None = None
    secondary_muscles: list[MuscleGroup] | None = None


class ExerciseResponse(BaseModel):
    """Serialized exercise with global/custom ownership flag and muscle mapping."""

    id: uuid.UUID
    user_id: uuid.UUID | None
    is_global: bool
    name: str
    equipment: EquipmentType
    is_compound: bool
    default_increment_kg: Decimal
    muscle_groups: list[ExerciseMuscleResponse]
    created_at: datetime
