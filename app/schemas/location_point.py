"""Pydantic schemas for LocationPoint entity."""

from typing import Optional
from pydantic import Field

from app.models.enums import LocationType
from app.schemas.base import BaseSchema


class LocationPointBase(BaseSchema):
    """Shared properties for LocationPoint."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Unique name of the access control point or workstation",
    )
    type: LocationType = Field(
        ...,
        description="Type of location point (ENTRY or WORKSTATION)",
    )


class LocationPointCreate(LocationPointBase):
    """Properties required to create a new LocationPoint."""

    pass


class LocationPointUpdate(BaseSchema):
    """Properties allowed when updating a LocationPoint."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    type: Optional[LocationType] = None


class LocationPointResponse(LocationPointBase):
    """LocationPoint representation returned in API responses."""

    id: int
