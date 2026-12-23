import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_bodyweight_service, get_current_user
from app.models.user import User
from app.schemas.bodyweight import BodyweightLogResponse, BodyweightUpsertRequest
from app.services.bodyweight_service import BodyweightService

router = APIRouter(prefix="/bodyweight", tags=["bodyweight"])


@router.get(
    "",
    response_model=list[BodyweightLogResponse],
    summary="List chronological bodyweight entries for the authenticated user",
)
async def list_bodyweight_logs(
    current_user: Annotated[User, Depends(get_current_user)],
    bodyweight_service: Annotated[BodyweightService, Depends(get_bodyweight_service)],
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> list[BodyweightLogResponse]:
    return await bodyweight_service.list_logs(
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
    )


@router.post(
    "",
    response_model=BodyweightLogResponse,
    status_code=status.HTTP_200_OK,
    summary="Record or update bodyweight for a calendar date (idempotent upsert)",
)
async def upsert_bodyweight_log(
    payload: BodyweightUpsertRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    bodyweight_service: Annotated[BodyweightService, Depends(get_bodyweight_service)],
) -> BodyweightLogResponse:
    return await bodyweight_service.upsert_log(current_user.id, payload)


@router.delete(
    "/{log_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user-owned bodyweight log entry",
)
async def delete_bodyweight_log(
    log_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    bodyweight_service: Annotated[BodyweightService, Depends(get_bodyweight_service)],
) -> Response:
    await bodyweight_service.delete_log(current_user.id, log_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
