import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class BodyweightUpsertRequest(BaseModel):
    """Payload to record or update bodyweight for a specific calendar date."""

    logged_date: date
    weight_kg: Decimal = Field(ge=Decimal("20.00"), le=Decimal("400.00"))
    notes: str | None = Field(default=None, max_length=255)


class BodyweightLogResponse(BaseModel):
    """Serialized bodyweight log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    logged_date: date
    weight_kg: Decimal
    notes: str | None
    created_at: datetime
