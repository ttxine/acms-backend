"""Pydantic schemas for Session (work and rest time-tracking) entity."""

from datetime import date, datetime
from typing import Literal, Optional
from pydantic import Field, model_validator

from app.models.enums import SessionType
from app.schemas.base import BaseSchema


def _validate_time_interval(
    start_time: Optional[datetime],
    end_time: Optional[datetime],
) -> None:
    """Validate timezone consistency and chronological order when both bounds exist."""
    if start_time is not None and end_time is not None:
        if (start_time.tzinfo is None) != (end_time.tzinfo is None):
            raise ValueError("start_time and end_time must both be timezone-aware or both naive")
        if end_time < start_time:
            raise ValueError("end_time cannot be earlier than start_time")


class SessionBase(BaseSchema):
    """Shared properties for Session."""

    person_id: int = Field(..., description="ID of associated employee")
    work_date: date = Field(..., description="Calendar date of the work shift")
    type: SessionType = Field(..., description="Type of session (WORK or REST)")
    start_time: datetime = Field(..., description="Session start timestamp")
    end_time: Optional[datetime] = Field(
        None,
        description="Session end timestamp (None while session is active)",
    )

    @model_validator(mode="after")
    def validate_time_interval(self) -> "SessionBase":
        """Ensure end_time is not earlier than start_time."""
        _validate_time_interval(self.start_time, self.end_time)
        return self


class SessionCreate(SessionBase):
    """Properties required to create a new Session."""

    pass


class SessionUpdate(BaseSchema):
    """Properties allowed when updating a Session."""

    work_date: Optional[date] = None
    type: Optional[SessionType] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_time_interval(self) -> "SessionUpdate":
        """Ensure end_time is not earlier than start_time if both are provided."""
        _validate_time_interval(self.start_time, self.end_time)
        return self


class SessionResponse(SessionBase):
    """Session representation returned in API responses."""

    id: int


class SessionCloseRequest(BaseSchema):
    """Optional payload for manually closing an active session."""

    end_time: Optional[datetime] = Field(
        None,
        description="Explicit UTC end timestamp (defaults to current UTC time when omitted)",
    )


class AttendanceSummaryResponse(BaseSchema):
    """Aggregated work and rest duration summary for an employee over a date range."""

    person_id: int
    start_date: date
    end_date: date
    work_seconds: int = Field(..., ge=0)
    rest_seconds: int = Field(..., ge=0)
    total_presence_seconds: int = Field(..., ge=0)
    current_status: Literal["WORK", "REST", "OUTSIDE"]
    active_session: Optional[SessionResponse] = None
