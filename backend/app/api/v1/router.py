from fastapi import APIRouter

from app.api.v1.routers import (
    analytics,
    auth,
    bodyweight,
    exercises,
    health,
    recommendations,
    routines,
    workouts,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(exercises.router)
api_v1_router.include_router(routines.router)
api_v1_router.include_router(workouts.router)
api_v1_router.include_router(bodyweight.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(recommendations.router)
