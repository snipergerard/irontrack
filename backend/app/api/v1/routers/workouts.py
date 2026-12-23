import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_user, get_workout_service
from app.models.user import User
from app.schemas.workout import (
    PaginatedWorkoutListResponse,
    WorkoutCompleteRequest,
    WorkoutSessionResponse,
    WorkoutSetCreateRequest,
    WorkoutSetResponse,
    WorkoutSetUpdateRequest,
    WorkoutStartRequest,
)
from app.services.workout_service import WorkoutService

router = APIRouter(prefix="/workouts", tags=["workouts"])


@router.get(
    "",
    response_model=PaginatedWorkoutListResponse,
    summary="List paginated workout history for the authenticated user",
)
async def list_workouts(
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedWorkoutListResponse:
    return await workout_service.list_sessions(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=WorkoutSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new workout session from a routine day or freestyle",
)
async def start_workout(
    payload: WorkoutStartRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> WorkoutSessionResponse:
    return await workout_service.start_session(current_user.id, payload)


@router.get(
    "/{session_id}",
    response_model=WorkoutSessionResponse,
    summary="Retrieve a user-owned workout session with all logged sets",
)
async def get_workout(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> WorkoutSessionResponse:
    return await workout_service.get_session(current_user.id, session_id)


@router.post(
    "/{session_id}/complete",
    response_model=WorkoutSessionResponse,
    summary="Mark a workout session as completed",
)
async def complete_workout(
    session_id: uuid.UUID,
    payload: WorkoutCompleteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> WorkoutSessionResponse:
    return await workout_service.complete_session(current_user.id, session_id, payload)


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user-owned workout session",
)
async def delete_workout(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> Response:
    await workout_service.delete_session(current_user.id, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{session_id}/sets",
    response_model=WorkoutSetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log a new set inside a workout session",
)
async def add_workout_set(
    session_id: uuid.UUID,
    payload: WorkoutSetCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> WorkoutSetResponse:
    return await workout_service.add_set(current_user.id, session_id, payload)


@router.patch(
    "/{session_id}/sets/{set_id}",
    response_model=WorkoutSetResponse,
    summary="Edit a logged set inside a workout session",
)
async def update_workout_set(
    session_id: uuid.UUID,
    set_id: uuid.UUID,
    payload: WorkoutSetUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> WorkoutSetResponse:
    return await workout_service.update_set(current_user.id, session_id, set_id, payload)


@router.delete(
    "/{session_id}/sets/{set_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a logged set from a workout session",
)
async def delete_workout_set(
    session_id: uuid.UUID,
    set_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    workout_service: Annotated[WorkoutService, Depends(get_workout_service)],
) -> Response:
    await workout_service.delete_set(current_user.id, session_id, set_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
