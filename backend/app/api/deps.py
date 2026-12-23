from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import InvalidTokenError
from app.db.session import get_db_session
from app.models.user import User
from app.repositories.bodyweight_repository import BodyweightRepository
from app.repositories.exercise_repository import ExerciseRepository
from app.repositories.health_repository import HealthRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.routine_repository import RoutineRepository
from app.repositories.user_repository import UserRepository
from app.repositories.workout_repository import WorkoutRepository
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import AuthService
from app.services.bodyweight_service import BodyweightService
from app.services.exercise_service import ExerciseService
from app.services.health_service import HealthService
from app.services.recommendation_service import RecommendationService
from app.services.routine_service import RoutineService
from app.services.workout_service import WorkoutService

bearer_scheme = HTTPBearer(auto_error=False)


def get_health_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthService:
    """Build HealthService with its repository dependency."""
    return HealthService(
        health_repository=HealthRepository(session),
        settings=settings,
    )


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    """Build AuthService with its repository dependencies."""
    return AuthService(
        session=session,
        user_repository=UserRepository(session),
        refresh_token_repository=RefreshTokenRepository(session),
        settings=settings,
    )


def get_exercise_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ExerciseService:
    """Build ExerciseService with its repository dependency."""
    return ExerciseService(
        session=session,
        exercise_repository=ExerciseRepository(session),
    )


def get_routine_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RoutineService:
    """Build RoutineService with its repository dependencies."""
    return RoutineService(
        session=session,
        routine_repository=RoutineRepository(session),
        exercise_repository=ExerciseRepository(session),
    )


def get_workout_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WorkoutService:
    """Build WorkoutService with its repository dependencies."""
    return WorkoutService(
        session=session,
        workout_repository=WorkoutRepository(session),
        routine_repository=RoutineRepository(session),
        exercise_repository=ExerciseRepository(session),
    )


def get_bodyweight_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BodyweightService:
    """Build BodyweightService with its repository dependency."""
    return BodyweightService(
        session=session,
        bodyweight_repository=BodyweightRepository(session),
    )


def get_analytics_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AnalyticsService:
    """Build AnalyticsService with its read repositories."""
    return AnalyticsService(
        workout_repository=WorkoutRepository(session),
        exercise_repository=ExerciseRepository(session),
        routine_repository=RoutineRepository(session),
        bodyweight_repository=BodyweightRepository(session),
    )


def get_recommendation_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RecommendationService:
    """Build RecommendationService with its read repositories."""
    return RecommendationService(
        exercise_repository=ExerciseRepository(session),
        workout_repository=WorkoutRepository(session),
        routine_repository=RoutineRepository(session),
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Extract Bearer JWT access token and return the authenticated active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidTokenError("Missing Bearer authentication credentials.")
    return await auth_service.get_user_from_access_token(credentials.credentials)
