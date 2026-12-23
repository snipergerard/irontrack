from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, get_recommendation_service
from app.models.enums import MuscleGroup
from app.models.user import User
from app.schemas.recommendation import SessionRecommendationResponse
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get(
    "/session",
    response_model=SessionRecommendationResponse,
    summary="Generate an intelligent 'What should I train today?' session plan",
)
async def recommend_today_session(
    current_user: Annotated[User, Depends(get_current_user)],
    recommendation_service: Annotated[
        RecommendationService,
        Depends(get_recommendation_service),
    ],
    available_minutes: Annotated[int, Query(ge=20, le=120)] = 45,
    weekly_set_target: Annotated[
        Decimal,
        Query(ge=Decimal("4.0"), le=Decimal("30.0")),
    ] = Decimal("12.0"),
    include_secondary: Annotated[bool, Query()] = True,
    focus_muscles: Annotated[list[MuscleGroup] | None, Query()] = None,
) -> SessionRecommendationResponse:
    """Recommend muscles, ordered exercises, loads, rest, warmup protocol, and form cues."""
    return await recommendation_service.recommend_today_session(
        user_id=current_user.id,
        available_minutes=available_minutes,
        weekly_set_target=weekly_set_target,
        include_secondary=include_secondary,
        focus_muscles=focus_muscles,
    )
