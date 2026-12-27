"""API v1 router aggregating all domain endpoint routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import faces, location_points, persons

api_router = APIRouter()
api_router.include_router(persons.router, prefix="/persons", tags=["persons"])
api_router.include_router(faces.router, prefix="/faces", tags=["faces"])
api_router.include_router(
    location_points.router,
    prefix="/location-points",
    tags=["location-points"],
)
