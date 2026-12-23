from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check payload reflecting real PostgreSQL connectivity."""

    status: Literal["ok", "unhealthy"]
    database: Literal["connected", "disconnected"]
    latency_ms: float | None = Field(default=None, ge=0.0)
    environment: str
