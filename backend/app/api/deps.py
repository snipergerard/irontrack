from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import InvalidTokenError
from app.db.session import get_db_session
from app.models.user import User
from app.repositories.health_repository import HealthRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.health_service import HealthService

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


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Extract Bearer JWT access token and return the authenticated active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidTokenError("Missing Bearer authentication credentials.")
    return await auth_service.get_user_from_access_token(credentials.credentials)
