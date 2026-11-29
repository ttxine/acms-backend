"""Pydantic schemas for Record (access log event) entity."""

from datetime import datetime
from typing import Optional
from pydantic import Field

from app.schemas.base import BaseSchema


class RecordBase(BaseSchema):
    """Shared properties for Record."""

    person_id: Optional[int] = Field(
        None,
        description="ID of recognized employee (None if person was not recognized)",
    )
    location_id: int = Field(
        ...,
        description="ID of the access control point or workstation",
    )
    is_entry: bool = Field(
        ...,
        description="True for entry/arrival, False for exit/departure",
    )
    confidence_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Biometric recognition confidence score between 0.0 and 1.0",
    )
    access_granted: bool = Field(
        ...,
        description="Whether physical or workstation access was granted",
    )


class RecordCreate(RecordBase):
    """Properties required to create a new access log Record."""

    timestamp: Optional[datetime] = Field(
        None,
        description="Optional event timestamp (defaults to database current timestamp)",
    )


class RecordUpdate(BaseSchema):
    """Properties allowed when updating a Record."""

    person_id: Optional[int] = None
    location_id: Optional[int] = None
    timestamp: Optional[datetime] = None
    is_entry: Optional[bool] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    access_granted: Optional[bool] = None


class RecordResponse(RecordBase):
    """Record representation returned in API responses."""

    id: int
    timestamp: datetime
