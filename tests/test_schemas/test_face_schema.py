"""Unit tests for Face Pydantic schemas and biometric embedding validation."""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from app.schemas.face import FaceCreate, FaceResponse, FaceUpdate


def test_face_create_valid() -> None:
    """Test valid FaceCreate schema instantiation with 512-dimensional embedding."""
    embedding = [0.1] * 512
    schema = FaceCreate(person_id=1, embedding=embedding)
    assert schema.person_id == 1
    assert len(schema.embedding) == 512
    assert schema.embedding[0] == 0.1


def test_face_create_invalid_dimensions_too_short() -> None:
    """Test that embedding with fewer than 512 dimensions fails validation."""
    short_embedding = [0.1] * 511
    with pytest.raises(ValidationError) as exc_info:
        FaceCreate(person_id=1, embedding=short_embedding)
    assert "embedding" in str(exc_info.value)


def test_face_create_invalid_dimensions_too_long() -> None:
    """Test that embedding with more than 512 dimensions fails validation."""
    long_embedding = [0.1] * 513
    with pytest.raises(ValidationError) as exc_info:
        FaceCreate(person_id=1, embedding=long_embedding)
    assert "embedding" in str(exc_info.value)


def test_face_create_empty_embedding() -> None:
    """Test that empty embedding fails validation."""
    with pytest.raises(ValidationError) as exc_info:
        FaceCreate(person_id=1, embedding=[])
    assert "embedding" in str(exc_info.value)


def test_face_create_invalid_element_types() -> None:
    """Test that non-float embedding elements fail validation."""
    invalid_elements = ["invalid"] * 512  # type: ignore[list-item]
    with pytest.raises(ValidationError) as exc_info:
        FaceCreate(person_id=1, embedding=invalid_elements)
    assert "embedding" in str(exc_info.value)


def test_face_create_missing_person_id() -> None:
    """Test that missing person_id fails validation."""
    with pytest.raises(ValidationError) as exc_info:
        FaceCreate(embedding=[0.1] * 512)  # type: ignore[call-arg]
    assert "person_id" in str(exc_info.value)


def test_face_update_valid_embedding() -> None:
    """Test FaceUpdate allows updating embedding with valid 512-dimension vector."""
    new_embedding = [0.2] * 512
    update_data = FaceUpdate(embedding=new_embedding)
    assert update_data.embedding == new_embedding


def test_face_update_invalid_embedding_length() -> None:
    """Test FaceUpdate rejects embedding with invalid dimensions."""
    with pytest.raises(ValidationError):
        FaceUpdate(embedding=[0.2] * 256)


def test_face_update_partial_empty() -> None:
    """Test FaceUpdate allows omitting all fields."""
    update_data = FaceUpdate()
    dumped = update_data.model_dump(exclude_unset=True)
    assert dumped == {}


def test_face_response_from_attributes() -> None:
    """Test FaceResponse serialization from ORM-like attributes."""
    now = datetime.now(timezone.utc)
    raw_embedding = [0.05] * 512

    class MockFaceORM:
        id = 42
        person_id = 7
        embedding = raw_embedding
        created_at = now

    response = FaceResponse.model_validate(MockFaceORM())
    assert response.id == 42
    assert response.person_id == 7
    assert len(response.embedding) == 512
    assert response.created_at == now
