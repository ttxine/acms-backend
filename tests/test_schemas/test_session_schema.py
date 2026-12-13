"""Unit tests for Session Pydantic schemas."""

from datetime import date, datetime, timedelta, timezone
import pytest
from pydantic import ValidationError

from app.models.enums import SessionType
from app.schemas.session import (
    AttendanceSummaryResponse,
    SessionCloseRequest,
    SessionCreate,
    SessionResponse,
    SessionUpdate,
)


def test_session_create_active_valid() -> None:
    """Test creating an active session schema (end_time=None)."""
    start = datetime(2026, 11, 29, 9, 0, 0, tzinfo=timezone.utc)
    schema = SessionCreate(
        person_id=1,
        work_date=date(2026, 11, 29),
        type=SessionType.WORK,
        start_time=start,
    )
    assert schema.person_id == 1
    assert schema.work_date == date(2026, 11, 29)
    assert schema.type == SessionType.WORK
    assert schema.start_time == start
    assert schema.end_time is None


def test_session_create_closed_valid_from_str() -> None:
    """Test creating a closed REST session coercing enum from string."""
    start = datetime(2026, 11, 29, 13, 0, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=45)
    schema = SessionCreate(
        person_id=2,
        work_date=date(2026, 11, 29),
        type="REST",  # type: ignore[arg-type]
        start_time=start,
        end_time=end,
    )
    assert schema.type == SessionType.REST
    assert schema.end_time == end


def test_session_create_end_before_start_fails() -> None:
    """Test that end_time earlier than start_time fails validation."""
    start = datetime(2026, 11, 29, 10, 0, 0, tzinfo=timezone.utc)
    end = start - timedelta(minutes=1)
    with pytest.raises(ValidationError):
        SessionCreate(
            person_id=1,
            work_date=date(2026, 11, 29),
            type=SessionType.WORK,
            start_time=start,
            end_time=end,
        )


def test_session_create_mixed_timezone_fails() -> None:
    """Test that mixing naive and timezone-aware timestamps fails validation."""
    start = datetime(2026, 11, 29, 9, 0, 0, tzinfo=timezone.utc)
    end_naive = datetime(2026, 11, 29, 18, 0, 0)
    with pytest.raises(ValidationError):
        SessionCreate(
            person_id=1,
            work_date=date(2026, 11, 29),
            type=SessionType.WORK,
            start_time=start,
            end_time=end_naive,
        )


def test_session_create_invalid_type() -> None:
    """Test that invalid SessionType fails validation."""
    with pytest.raises(ValidationError):
        SessionCreate(
            person_id=1,
            work_date=date(2026, 11, 29),
            type="VACATION",  # type: ignore[arg-type]
            start_time=datetime(2026, 11, 29, 9, 0, 0, tzinfo=timezone.utc),
        )


def test_session_update_partial_and_validation() -> None:
    """Test SessionUpdate partial fields and time order validation."""
    end = datetime(2026, 11, 29, 17, 30, 0, tzinfo=timezone.utc)
    close_update = SessionUpdate(end_time=end)
    assert close_update.model_dump(exclude_unset=True) == {"end_time": end}

    with pytest.raises(ValidationError):
        SessionUpdate(
            start_time=end,
            end_time=end - timedelta(hours=1),
        )


def test_session_response_from_attributes() -> None:
    """Test SessionResponse serialization from ORM attributes."""
    start = datetime(2026, 11, 29, 9, 0, 0, tzinfo=timezone.utc)

    class MockSessionORM:
        id = 77
        person_id = 5
        work_date = date(2026, 11, 29)
        type = SessionType.WORK
        start_time = start
        end_time = None

    response = SessionResponse.model_validate(MockSessionORM())
    assert response.id == 77
    assert response.person_id == 5
    assert response.work_date == date(2026, 11, 29)
    assert response.type == SessionType.WORK
    assert response.start_time == start
    assert response.end_time is None



def test_session_close_request_and_summary_response() -> None:
    """Test SessionCloseRequest and AttendanceSummaryResponse validation."""
    empty_close = SessionCloseRequest()
    assert empty_close.end_time is None

    ts = datetime(2026, 12, 10, 18, 0, 0, tzinfo=timezone.utc)
    explicit_close = SessionCloseRequest(end_time=ts)
    assert explicit_close.end_time == ts

    summary = AttendanceSummaryResponse(
        person_id=10,
        start_date=date(2026, 12, 10),
        end_date=date(2026, 12, 10),
        work_seconds=28800,
        rest_seconds=3600,
        total_presence_seconds=32400,
        current_status="OUTSIDE",
        active_session=None,
    )
    assert summary.total_presence_seconds == 32400
    assert summary.current_status == "OUTSIDE"

    with pytest.raises(ValidationError):
        AttendanceSummaryResponse(
            person_id=10,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 10),
            work_seconds=-1,
            rest_seconds=0,
            total_presence_seconds=0,
            current_status="OUTSIDE",
        )
