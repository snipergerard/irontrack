import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_user, get_exercise_service
from app.models.enums import MuscleGroup
from app.models.user import User
from app.schemas.exercise import (
    ExerciseCreateRequest,
    ExerciseResponse,
    ExerciseUpdateRequest,
)
from app.services.exercise_service import ExerciseService

router = APIRouter(prefix="/exercises", tags=["exercises"])


@router.get(
    "",
    response_model=list[ExerciseResponse],
    summary="List global catalog exercises and the authenticated user's custom exercises",
)
async def list_exercises(
    current_user: Annotated[User, Depends(get_current_user)],
    exercise_service: Annotated[ExerciseService, Depends(get_exercise_service)],
    muscle_group: Annotated[MuscleGroup | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> list[ExerciseResponse]:
    return await exercise_service.list_exercises(
        user_id=current_user.id,
        muscle_group=muscle_group,
        search=search,
    )


@router.post(
    "",
    response_model=ExerciseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom exercise owned by the authenticated user",
)
async def create_exercise(
    payload: ExerciseCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    exercise_service: Annotated[ExerciseService, Depends(get_exercise_service)],
) -> ExerciseResponse:
    return await exercise_service.create_custom_exercise(current_user.id, payload)


@router.get(
    "/{exercise_id}",
    response_model=ExerciseResponse,
    summary="Retrieve a global or user-owned exercise by ID",
)
async def get_exercise(
    exercise_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    exercise_service: Annotated[ExerciseService, Depends(get_exercise_service)],
) -> ExerciseResponse:
    return await exercise_service.get_exercise(current_user.id, exercise_id)


@router.patch(
    "/{exercise_id}",
    response_model=ExerciseResponse,
    summary="Update a user-owned custom exercise (global exercises are protected)",
)
async def update_exercise(
    exercise_id: uuid.UUID,
    payload: ExerciseUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    exercise_service: Annotated[ExerciseService, Depends(get_exercise_service)],
) -> ExerciseResponse:
    return await exercise_service.update_custom_exercise(current_user.id, exercise_id, payload)


@router.delete(
    "/{exercise_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user-owned custom exercise (global exercises are protected)",
)
async def delete_exercise(
    exercise_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    exercise_service: Annotated[ExerciseService, Depends(get_exercise_service)],
) -> Response:
    await exercise_service.delete_custom_exercise(current_user.id, exercise_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
