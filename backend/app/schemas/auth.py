import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UnitPreference


class RegisterRequest(BaseModel):
    """Payload for athlete registration."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    unit_preference: UnitPreference = UnitPreference.KG


class LoginRequest(BaseModel):
    """Payload for athlete login."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    """Payload for refresh token rotation."""

    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    """Payload for revoking an active refresh token."""

    refresh_token: str = Field(min_length=1)


class UserResponse(BaseModel):
    """Public user profile returned by authentication endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    display_name: str
    unit_preference: UnitPreference
    is_active: bool
    created_at: datetime


class TokenPairResponse(BaseModel):
    """Access and refresh JWT pair delivered over JSON."""

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)


class AuthResponse(BaseModel):
    """Combined user profile and issued token pair."""

    user: UserResponse
    tokens: TokenPairResponse
