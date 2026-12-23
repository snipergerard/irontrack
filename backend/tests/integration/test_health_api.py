from unittest.mock import AsyncMock

from httpx import ASGITransport, AsyncClient

from app.api.deps import get_health_service
from app.core.config import Settings
from app.main import create_app
from app.services.health_service import HealthService


async def test_root_and_v1_health_return_200_with_live_postgres(client: AsyncClient) -> None:
    root_resp = await client.get("/health")
    assert root_resp.status_code == 200
    root_body = root_resp.json()
    assert root_body["status"] == "ok"
    assert root_body["database"] == "connected"
    assert isinstance(root_body["latency_ms"], float)
    assert root_body["latency_ms"] >= 0.0

    v1_resp = await client.get("/api/v1/health")
    assert v1_resp.status_code == 200
    assert v1_resp.json()["database"] == "connected"


async def test_health_returns_503_when_database_unreachable() -> None:
    fastapi_app = create_app()
    failing_repo = AsyncMock()
    failing_repo.ping.side_effect = OSError("Postgres down")

    fastapi_app.dependency_overrides[get_health_service] = lambda: HealthService(
        health_repository=failing_repo,
        settings=Settings(environment="test"),
    )

    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        response = await async_client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unhealthy"
    assert body["database"] == "disconnected"
    assert body["latency_ms"] is None
