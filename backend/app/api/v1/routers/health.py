from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_health_service
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verify API and live PostgreSQL database connectivity",
)
async def health_check(
    response: Response,
    health_service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse:
    """Return 200 OK when PostgreSQL is reachable, or 503 Service Unavailable otherwise."""
    result = await health_service.check_health()
    if result.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
