"""Unit tests for Person Pydantic schemas."""

import pytest
from pydantic import ValidationError

from app.schemas.person import PersonCreate, PersonResponse, PersonUpdate


def test_person_create_valid() -> None:
    """Test valid PersonCreate schema instantiation."""
    schema = PersonCreate(full_name="Иван Иванов", department="IT", is_active=True)
    assert schema.full_name == "Иван Иванов"
    assert schema.department == "IT"
    assert schema.is_active is True


def test_person_create_defaults() -> None:
    """Test PersonCreate schema default values."""
    schema = PersonCreate(full_name="Петр Петров")
    assert schema.full_name == "Петр Петров"
    assert schema.department is None
    assert schema.is_active is True


def test_person_create_empty_name() -> None:
    """Test that empty full_name fails validation."""
    with pytest.raises(ValidationError):
        PersonCreate(full_name="")


def test_person_update_partial() -> None:
    """Test PersonUpdate allows partial fields."""
    update_data = PersonUpdate(is_active=False)
    dumped = update_data.model_dump(exclude_unset=True)
    assert dumped == {"is_active": False}
    assert "full_name" not in dumped
    assert "department" not in dumped


def test_person_response_from_attributes() -> None:
    """Test PersonResponse from attributes (ORM mode)."""
    class MockPersonORM:
        id = 10
        full_name = "Анна Смирнова"
        department = "Security"
        is_active = True

    response = PersonResponse.model_validate(MockPersonORM())
    assert response.id == 10
    assert response.full_name == "Анна Смирнова"
    assert response.department == "Security"
    assert response.is_active is True
