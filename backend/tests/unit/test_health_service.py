from unittest.mock import AsyncMock

from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.services.health_service import HealthService


async def test_health_service_returns_ok_with_latency() -> None:
    repo = AsyncMock()
    repo.ping.return_value = 1.42
    service = HealthService(repo, Settings(environment="test"))

    result = await service.check_health()

    assert result.status == "ok"
    assert result.database == "connected"
    assert result.latency_ms == 1.42
    assert result.environment == "test"


async def test_health_service_returns_unhealthy_on_db_error() -> None:
    repo = AsyncMock()
    repo.ping.side_effect = OperationalError("SELECT 1", {}, Exception("connection refused"))
    service = HealthService(repo, Settings(environment="test"))

    result = await service.check_health()

    assert result.status == "unhealthy"
    assert result.database == "disconnected"
    assert result.latency_ms is None
