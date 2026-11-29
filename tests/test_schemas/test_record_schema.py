"""Unit tests for Record Pydantic schemas."""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from app.schemas.record import RecordCreate, RecordResponse, RecordUpdate


def test_record_create_valid_granted() -> None:
    """Test valid RecordCreate schema for a granted entry event."""
    now = datetime.now(timezone.utc)
    schema = RecordCreate(
        person_id=10,
        location_id=2,
        is_entry=True,
        confidence_score=0.96,
        access_granted=True,
        timestamp=now,
    )
    assert schema.person_id == 10
    assert schema.location_id == 2
    assert schema.is_entry is True
    assert schema.confidence_score == 0.96
    assert schema.access_granted is True
    assert schema.timestamp == now


def test_record_create_unknown_person_denied() -> None:
    """Test RecordCreate allows nullable person_id and confidence_score for denied attempts."""
    schema = RecordCreate(
        person_id=None,
        location_id=1,
        is_entry=True,
        confidence_score=None,
        access_granted=False,
    )
    assert schema.person_id is None
    assert schema.confidence_score is None
    assert schema.access_granted is False
    assert schema.timestamp is None


def test_record_create_confidence_score_bounds() -> None:
    """Test confidence_score validates [0.0, 1.0] range."""
    assert RecordCreate(
        location_id=1, is_entry=True, confidence_score=0.0, access_granted=False
    ).confidence_score == 0.0
    assert RecordCreate(
        location_id=1, is_entry=True, confidence_score=1.0, access_granted=True
    ).confidence_score == 1.0

    with pytest.raises(ValidationError):
        RecordCreate(location_id=1, is_entry=True, confidence_score=-0.01, access_granted=False)

    with pytest.raises(ValidationError):
        RecordCreate(location_id=1, is_entry=True, confidence_score=1.01, access_granted=True)


def test_record_create_missing_required_fields() -> None:
    """Test RecordCreate rejects missing required fields."""
    with pytest.raises(ValidationError):
        RecordCreate(person_id=1, is_entry=True, access_granted=True)  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        RecordCreate(location_id=1, access_granted=True)  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        RecordCreate(location_id=1, is_entry=True)  # type: ignore[call-arg]


def test_record_update_partial() -> None:
    """Test RecordUpdate allows partial fields."""
    update = RecordUpdate(access_granted=False, confidence_score=0.45)
    dumped = update.model_dump(exclude_unset=True)
    assert dumped == {"access_granted": False, "confidence_score": 0.45}


def test_record_response_from_attributes() -> None:
    """Test RecordResponse serialization from ORM attributes including nullable person_id."""
    now = datetime.now(timezone.utc)

    class MockRecordORM:
        id = 1001
        person_id = None
        location_id = 3
        timestamp = now
        is_entry = False
        confidence_score = 0.88
        access_granted = True

    response = RecordResponse.model_validate(MockRecordORM())
    assert response.id == 1001
    assert response.person_id is None
    assert response.location_id == 3
    assert response.timestamp == now
    assert response.is_entry is False
    assert response.confidence_score == 0.88
    assert response.access_granted is True
