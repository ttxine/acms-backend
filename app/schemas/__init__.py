"""Pydantic schemas package."""

from app.schemas.base import BaseSchema
from app.schemas.face import (
    FaceBase,
    FaceCreate,
    FaceRecognizeMatch,
    FaceRecognizeRequest,
    FaceResponse,
    FaceUpdate,
)
from app.schemas.location_point import (
    LocationPointBase,
    LocationPointCreate,
    LocationPointResponse,
    LocationPointUpdate,
)
from app.schemas.person import PersonBase, PersonCreate, PersonResponse, PersonUpdate
from app.schemas.record import RecordBase, RecordCreate, RecordResponse, RecordUpdate
from app.schemas.session import (
    AttendanceSummaryResponse,
    SessionBase,
    SessionCloseRequest,
    SessionCreate,
    SessionResponse,
    SessionUpdate,
)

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
    "FaceRecognizeRequest",
    "FaceRecognizeMatch",
    "LocationPointBase",
    "LocationPointCreate",
    "LocationPointUpdate",
    "LocationPointResponse",
    "RecordBase",
    "RecordCreate",
    "RecordUpdate",
    "RecordResponse",
    "SessionBase",
    "SessionCreate",
    "SessionUpdate",
    "SessionResponse",
    "SessionCloseRequest",
    "AttendanceSummaryResponse",
]
