import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_current_user, get_routine_service
from app.models.user import User
from app.schemas.routine import (
    RoutineCreateRequest,
    RoutineResponse,
    RoutineUpdateRequest,
)
from app.services.routine_service import RoutineService

router = APIRouter(prefix="/routines", tags=["routines"])


@router.get(
    "",
    response_model=list[RoutineResponse],
    summary="List all training routines owned by the authenticated user",
)
async def list_routines(
    current_user: Annotated[User, Depends(get_current_user)],
    routine_service: Annotated[RoutineService, Depends(get_routine_service)],
) -> list[RoutineResponse]:
    return await routine_service.list_routines(current_user.id)


@router.post(
    "",
    response_model=RoutineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new training routine with ordered days and exercise targets",
)
async def create_routine(
    payload: RoutineCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    routine_service: Annotated[RoutineService, Depends(get_routine_service)],
) -> RoutineResponse:
    return await routine_service.create_routine(current_user.id, payload)


@router.get(
    "/{routine_id}",
    response_model=RoutineResponse,
    summary="Get a single user-owned training routine",
)
async def get_routine(
    routine_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    routine_service: Annotated[RoutineService, Depends(get_routine_service)],
) -> RoutineResponse:
    return await routine_service.get_routine(current_user.id, routine_id)


@router.put(
    "/{routine_id}",
    response_model=RoutineResponse,
    summary="Update a user-owned training routine and its ordered exercises",
)
async def update_routine(
    routine_id: uuid.UUID,
    payload: RoutineUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    routine_service: Annotated[RoutineService, Depends(get_routine_service)],
) -> RoutineResponse:
    return await routine_service.update_routine(current_user.id, routine_id, payload)


@router.delete(
    "/{routine_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user-owned training routine",
)
async def delete_routine(
    routine_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    routine_service: Annotated[RoutineService, Depends(get_routine_service)],
) -> Response:
    await routine_service.delete_routine(current_user.id, routine_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
