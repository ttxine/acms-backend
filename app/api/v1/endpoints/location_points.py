"""REST API endpoints for LocationPoint (access gate / workstation) management."""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import DbSession
from app.crud.location_point import location_point as crud_location_point
from app.models.enums import LocationType
from app.schemas.location_point import (
    LocationPointCreate,
    LocationPointResponse,
    LocationPointUpdate,
)

router = APIRouter()


@router.get("/", response_model=list[LocationPointResponse])
async def list_location_points(
    db: DbSession,
    location_type: Optional[LocationType] = Query(None, description="Filter by location type"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> list[LocationPointResponse]:
    """List location points with optional type filter and pagination."""
    if location_type is not None:
        items = await crud_location_point.get_by_type(
            db,
            location_type=location_type,
            skip=skip,
            limit=limit,
        )
    else:
        items = await crud_location_point.get_multi(db, skip=skip, limit=limit)
    return [LocationPointResponse.model_validate(item) for item in items]


@router.post("/", response_model=LocationPointResponse, status_code=status.HTTP_201_CREATED)
async def create_location_point(
    payload: LocationPointCreate,
    db: DbSession,
) -> LocationPointResponse:
    """Create a new location point; returns 409 Conflict if name already exists."""
    existing = await crud_location_point.get_by_name(db, name=payload.name)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"LocationPoint with name '{payload.name}' already exists",
        )
    try:
        created = await crud_location_point.create(db, obj_in=payload)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"LocationPoint with name '{payload.name}' already exists",
        ) from exc
    return LocationPointResponse.model_validate(created)


@router.get("/{location_id}", response_model=LocationPointResponse)
async def get_location_point(
    location_id: int,
    db: DbSession,
) -> LocationPointResponse:
    """Retrieve a single location point by ID."""
    db_location = await crud_location_point.get(db, location_id)
    if db_location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LocationPoint not found")
    return LocationPointResponse.model_validate(db_location)


@router.patch("/{location_id}", response_model=LocationPointResponse)
async def update_location_point(
    location_id: int,
    payload: LocationPointUpdate,
    db: DbSession,
) -> LocationPointResponse:
    """Partially update a location point; returns 409 Conflict on duplicate name."""
    db_location = await crud_location_point.get(db, location_id)
    if db_location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LocationPoint not found")

    if payload.name is not None and payload.name != db_location.name:
        existing = await crud_location_point.get_by_name(db, name=payload.name)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"LocationPoint with name '{payload.name}' already exists",
            )

    try:
        updated = await crud_location_point.update(db, db_obj=db_location, obj_in=payload)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="LocationPoint name must be unique",
        ) from exc
    return LocationPointResponse.model_validate(updated)


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location_point(
    location_id: int,
    db: DbSession,
) -> Response:
    """Delete a location point; returns 409 Conflict when access records reference it."""
    db_location = await crud_location_point.get(db, location_id)
    if db_location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LocationPoint not found")

    try:
        await crud_location_point.remove(db, id=location_id)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete LocationPoint because access records reference it",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
