import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_analytics_service, get_current_user
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsRecommendationsResponse,
    BodyweightTrendResponse,
    E1RMHistoryResponse,
    ExerciseProgressionResponse,
    WeeklyVolumeResponse,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/e1rm/{exercise_id}",
    response_model=E1RMHistoryResponse,
    summary="Session-by-session best estimated 1RM evolution for an exercise",
)
async def get_e1rm_evolution(
    exercise_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    analytics_service: Annotated[AnalyticsService, Depends(get_analytics_service)],
) -> E1RMHistoryResponse:
    return await analytics_service.get_e1rm_history(current_user.id, exercise_id)


@router.get(
    "/volume",
    response_model=WeeklyVolumeResponse,
    summary="Weekly effective sets per muscle group (with secondary muscle toggle)",
)
async def get_weekly_volume(
    current_user: Annotated[User, Depends(get_current_user)],
    analytics_service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    include_secondary: Annotated[bool, Query()] = True,
    weeks: Annotated[int, Query(ge=1, le=52)] = 8,
) -> WeeklyVolumeResponse:
    return await analytics_service.get_weekly_volume(
        user_id=current_user.id,
        include_secondary=include_secondary,
        weeks=weeks,
    )


@router.get(
    "/bodyweight",
    response_model=BodyweightTrendResponse,
    summary="Bodyweight trend with true 7-day calendar rolling average and net weekly change",
)
async def get_bodyweight_trend(
    current_user: Annotated[User, Depends(get_current_user)],
    analytics_service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    days: Annotated[int, Query(ge=7, le=3650)] = 90,
) -> BodyweightTrendResponse:
    return await analytics_service.get_bodyweight_trend(
        user_id=current_user.id,
        days=days,
    )


@router.get(
    "/progression/{exercise_id}",
    response_model=ExerciseProgressionResponse,
    summary="Double-progression next-session recommendation for a specific exercise",
)
async def get_exercise_progression(
    exercise_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    analytics_service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    target_rep_min: Annotated[int | None, Query(ge=1, le=100)] = None,
    target_rep_max: Annotated[int | None, Query(ge=1, le=100)] = None,
) -> ExerciseProgressionResponse:
    return await analytics_service.get_exercise_progression(
        user_id=current_user.id,
        exercise_id=exercise_id,
        target_rep_min=target_rep_min,
        target_rep_max=target_rep_max,
    )


@router.get(
    "/recommendations",
    response_model=AnalyticsRecommendationsResponse,
    summary="Active double-progression targets and compound stagnation/deload alerts",
)
async def get_recommendations_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    analytics_service: Annotated[AnalyticsService, Depends(get_analytics_service)],
) -> AnalyticsRecommendationsResponse:
    return await analytics_service.get_recommendations_summary(current_user.id)
