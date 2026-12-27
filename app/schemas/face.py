"""Pydantic schemas for Face biometrics entity."""

from datetime import datetime
from typing import Optional
from pydantic import Field

from app.schemas.base import BaseSchema


class FaceBase(BaseSchema):
    """Shared properties for Face."""

    person_id: int = Field(..., description="ID of associated employee")
    embedding: list[float] = Field(
        ...,
        min_length=512,
        max_length=512,
        description="512-dimensional biometric vector embedding",
    )


class FaceCreate(FaceBase):
    """Properties required to register a new face embedding."""

    pass


class FaceUpdate(BaseSchema):
    """Properties allowed when updating a face record."""

    person_id: Optional[int] = Field(None, description="ID of associated employee")
    embedding: Optional[list[float]] = Field(
        None,
        min_length=512,
        max_length=512,
        description="512-dimensional biometric vector embedding",
    )


class FaceResponse(FaceBase):
    """Face representation returned in API responses."""

    id: int
    created_at: datetime


class FaceRecognizeRequest(BaseSchema):
    """Payload for biometric face recognition search."""

    embedding: list[float] = Field(
        ...,
        min_length=512,
        max_length=512,
        description="512-dimensional query vector embedding",
    )
    limit: int = Field(
        1,
        ge=1,
        le=50,
        description="Maximum number of nearest candidates to return",
    )
    threshold: Optional[float] = Field(
        None,
        ge=0.0,
        le=2.0,
        description="Optional maximum cosine distance cutoff",
    )


class FaceRecognizeMatch(BaseSchema):
    """Single recognition candidate returned by POST /api/v1/faces/recognize."""

    face_id: int
    person_id: int
    full_name: str
    department: Optional[str] = None
    is_active: bool
    distance: float = Field(..., ge=0.0, le=2.0)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
