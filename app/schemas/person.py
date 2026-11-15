"""Pydantic schemas for Person entity."""

from typing import Optional
from pydantic import Field

from app.schemas.base import BaseSchema


class PersonBase(BaseSchema):
    """Shared properties for Person."""

    full_name: str = Field(..., min_length=1, max_length=255, description="Full name of employee")
    department: Optional[str] = Field(None, max_length=255, description="Department name or code")
    is_active: bool = Field(True, description="Whether employee is currently active")


class PersonCreate(PersonBase):
    """Properties required to create a new Person."""

    pass


class PersonUpdate(BaseSchema):
    """Properties allowed when updating a Person."""

    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    department: Optional[str] = Field(None, max_length=255)
    is_active: Optional[bool] = None


class PersonResponse(PersonBase):
    """Person representation returned in API responses."""

    id: int
