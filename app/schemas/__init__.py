"""Pydantic schemas package."""

from app.schemas.base import BaseSchema
from app.schemas.face import FaceBase, FaceCreate, FaceResponse, FaceUpdate
from app.schemas.location_point import (
    LocationPointBase,
    LocationPointCreate,
    LocationPointResponse,
    LocationPointUpdate,
)
from app.schemas.person import PersonBase, PersonCreate, PersonResponse, PersonUpdate
from app.schemas.record import RecordBase, RecordCreate, RecordResponse, RecordUpdate

__all__ = [
    "BaseSchema",
    "PersonBase",
    "PersonCreate",
    "PersonUpdate",
    "PersonResponse",
    "FaceBase",
    "FaceCreate",
    "FaceUpdate",
    "FaceResponse",
    "LocationPointBase",
    "LocationPointCreate",
    "LocationPointUpdate",
    "LocationPointResponse",
    "RecordBase",
    "RecordCreate",
    "RecordUpdate",
    "RecordResponse",
]
