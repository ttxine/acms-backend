"""Integration tests for LocationPoint CRUD operations."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.location_point import location_point as crud_location_point
from app.models.enums import LocationType
from app.schemas.location_point import LocationPointCreate, LocationPointUpdate

pytestmark = pytest.mark.asyncio


async def test_create_and_get_location_point(async_session: AsyncSession) -> None:
    """Test creating a location point and retrieving it by ID."""
    schema = LocationPointCreate(name="Центральный турникет", type=LocationType.ENTRY)
    created = await crud_location_point.create(async_session, obj_in=schema)

    assert created.id is not None
    assert created.name == "Центральный турникет"
    assert created.type == LocationType.ENTRY

    fetched = await crud_location_point.get(async_session, id=created.id)
    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.name == "Центральный турникет"


async def test_update_location_point(async_session: AsyncSession) -> None:
    """Test partial update of location point name and type."""
    created = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Терминал 1", type=LocationType.ENTRY),
    )

    updated = await crud_location_point.update(
        async_session,
        db_obj=created,
        obj_in=LocationPointUpdate(name="Терминал цеха", type=LocationType.WORKSTATION),
    )

    assert updated.id == created.id
    assert updated.name == "Терминал цеха"
    assert updated.type == LocationType.WORKSTATION


async def test_remove_location_point(async_session: AsyncSession) -> None:
    """Test removing a location point with no linked records."""
    created = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Временный пост", type=LocationType.ENTRY),
    )
    loc_id = created.id

    removed = await crud_location_point.remove(async_session, id=loc_id)
    assert removed is not None
    assert removed.id == loc_id

    assert await crud_location_point.get(async_session, id=loc_id) is None


async def test_unique_name_constraint(async_session: AsyncSession) -> None:
    """Test that creating two location points with the same name raises IntegrityError."""
    await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Уникальный пост", type=LocationType.ENTRY),
    )

    with pytest.raises(IntegrityError):
        await crud_location_point.create(
            async_session,
            obj_in=LocationPointCreate(name="Уникальный пост", type=LocationType.WORKSTATION),
        )
    await async_session.rollback()


async def test_get_by_type(async_session: AsyncSession) -> None:
    """Test filtering location points by LocationType."""
    entry_loc = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Проходная 1", type=LocationType.ENTRY),
    )
    work_loc = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Станция сборки #4", type=LocationType.WORKSTATION),
    )

    entries = await crud_location_point.get_by_type(async_session, location_type=LocationType.ENTRY)
    workstations = await crud_location_point.get_by_type(async_session, location_type=LocationType.WORKSTATION)

    entry_ids = [loc.id for loc in entries]
    work_ids = [loc.id for loc in workstations]

    assert entry_loc.id in entry_ids
    assert work_loc.id not in entry_ids
    assert work_loc.id in work_ids
    assert entry_loc.id not in work_ids


async def test_get_by_name(async_session: AsyncSession) -> None:
    """Test fetching a location point by its unique name."""
    created = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Кабинет 305", type=LocationType.WORKSTATION),
    )

    found = await crud_location_point.get_by_name(async_session, name="Кабинет 305")
    assert found is not None
    assert found.id == created.id

    missing = await crud_location_point.get_by_name(async_session, name="Несуществующая точка")
    assert missing is None


async def test_create_location_point_with_commit_false(async_session: AsyncSession) -> None:
    """Test creating a location point with commit=False (flush only)."""
    created = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Атомарная точка", type=LocationType.ENTRY),
        commit=False,
    )

    assert created.id is not None
    assert created.name == "Атомарная точка"
