"""Integration tests for Person CRUD operations."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.person import person as crud_person
from app.schemas.person import PersonCreate, PersonUpdate

pytestmark = pytest.mark.asyncio


async def test_create_and_get_person(async_session: AsyncSession) -> None:
    """Test creating a person and retrieving by ID."""
    create_schema = PersonCreate(full_name="Алексей Морозов", department="DevOps", is_active=True)
    created = await crud_person.create(async_session, obj_in=create_schema)

    assert created.id is not None
    assert created.full_name == "Алексей Морозов"
    assert created.department == "DevOps"
    assert created.is_active is True

    fetched = await crud_person.get(async_session, id=created.id)
    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.full_name == "Алексей Морозов"


async def test_update_person(async_session: AsyncSession) -> None:
    """Test updating person attributes."""
    created = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name="Ольга Николаева", department="QA"),
    )

    update_schema = PersonUpdate(department="Lead QA", is_active=False)
    updated = await crud_person.update(async_session, db_obj=created, obj_in=update_schema)

    assert updated.department == "Lead QA"
    assert updated.is_active is False
    assert updated.full_name == "Ольга Николаева"


async def test_remove_person(async_session: AsyncSession) -> None:
    """Test removing a person."""
    created = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name="Удаляемый Сотрудник"),
    )
    person_id = created.id

    removed = await crud_person.remove(async_session, id=person_id)
    assert removed is not None
    assert removed.id == person_id

    fetched = await crud_person.get(async_session, id=person_id)
    assert fetched is None


async def test_get_multi_by_status(async_session: AsyncSession) -> None:
    """Test filtering people by active status."""
    p1 = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Активный 1", is_active=True))
    p2 = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Неактивный 1", is_active=False))

    active_people = await crud_person.get_multi_by_status(async_session, is_active=True)
    inactive_people = await crud_person.get_multi_by_status(async_session, is_active=False)

    active_ids = [p.id for p in active_people]
    inactive_ids = [p.id for p in inactive_people]

    assert p1.id in active_ids
    assert p2.id not in active_ids
    assert p2.id in inactive_ids
    assert p1.id not in inactive_ids


async def test_get_by_department(async_session: AsyncSession) -> None:
    """Test filtering people by department."""
    dep_name = "Security Research Dept"
    p = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Инженер", department=dep_name))

    dept_people = await crud_person.get_by_department(async_session, department=dep_name)
    assert len(dept_people) >= 1
    assert any(item.id == p.id for item in dept_people)


async def test_create_with_commit_false(async_session: AsyncSession) -> None:
    """Test creating record with commit=False (flushes only)."""
    create_schema = PersonCreate(full_name="Атомарный Сотрудник", department="Finance")
    created = await crud_person.create(async_session, obj_in=create_schema, commit=False)

    # Primary key should be assigned upon flush
    assert created.id is not None
    assert created.full_name == "Атомарный Сотрудник"
