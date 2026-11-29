"""Unit tests for LocationPoint Pydantic schemas."""

import pytest
from pydantic import ValidationError

from app.models.enums import LocationType
from app.schemas.location_point import (
    LocationPointCreate,
    LocationPointResponse,
    LocationPointUpdate,
)


def test_location_point_create_valid_entry() -> None:
    """Test valid LocationPointCreate schema with ENTRY type."""
    schema = LocationPointCreate(name="Главный вход", type=LocationType.ENTRY)
    assert schema.name == "Главный вход"
    assert schema.type == LocationType.ENTRY


def test_location_point_create_valid_workstation_from_str() -> None:
    """Test valid LocationPointCreate coercing string enum value."""
    schema = LocationPointCreate(name="Рабочее место #12", type="WORKSTATION")  # type: ignore[arg-type]
    assert schema.name == "Рабочее место #12"
    assert schema.type == LocationType.WORKSTATION


def test_location_point_create_empty_name() -> None:
    """Test that empty name fails validation."""
    with pytest.raises(ValidationError):
        LocationPointCreate(name="", type=LocationType.ENTRY)


def test_location_point_create_too_long_name() -> None:
    """Test that name exceeding 255 characters fails validation."""
    with pytest.raises(ValidationError):
        LocationPointCreate(name="A" * 256, type=LocationType.ENTRY)


def test_location_point_create_invalid_type() -> None:
    """Test that invalid LocationType fails validation."""
    with pytest.raises(ValidationError):
        LocationPointCreate(name="КПП-2", type="GARAGE")  # type: ignore[arg-type]


def test_location_point_update_partial() -> None:
    """Test LocationPointUpdate allows partial updates."""
    update_name = LocationPointUpdate(name="Запасной выход")
    dumped = update_name.model_dump(exclude_unset=True)
    assert dumped == {"name": "Запасной выход"}
    assert "type" not in dumped

    update_type = LocationPointUpdate(type=LocationType.WORKSTATION)
    assert update_type.model_dump(exclude_unset=True) == {"type": LocationType.WORKSTATION}


def test_location_point_response_from_attributes() -> None:
    """Test LocationPointResponse serialization from ORM attributes."""
    class MockLocationPointORM:
        id = 3
        name = "Турникет А"
        type = LocationType.ENTRY

    response = LocationPointResponse.model_validate(MockLocationPointORM())
    assert response.id == 3
    assert response.name == "Турникет А"
    assert response.type == LocationType.ENTRY
