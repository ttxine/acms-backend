"""API v1 router aggregating all domain endpoint routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import persons

api_router = APIRouter()
api_router.include_router(persons.router, prefix="/persons", tags=["persons"])
