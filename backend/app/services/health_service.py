from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.repositories.health_repository import HealthRepository
from app.schemas.health import HealthResponse


class HealthService:
    """Service that verifies live database connectivity."""

    def __init__(self, health_repository: HealthRepository, settings: Settings) -> None:
        self._health_repository = health_repository
        self._settings = settings

    async def check_health(self) -> HealthResponse:
        """Return service health including PostgreSQL reachability and latency."""
        try:
            latency_ms = await self._health_repository.ping()
            return HealthResponse(
                status="ok",
                database="connected",
                latency_ms=latency_ms,
                environment=self._settings.environment,
            )
        except (SQLAlchemyError, OSError):
            return HealthResponse(
                status="unhealthy",
                database="disconnected",
                latency_ms=None,
                environment=self._settings.environment,
            )
