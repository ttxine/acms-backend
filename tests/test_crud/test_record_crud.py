"""Integration tests for Record CRUD operations and audit-safe FK constraints."""

from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.location_point import location_point as crud_location_point
from app.crud.person import person as crud_person
from app.crud.record import record as crud_record
from app.models.enums import LocationType
from app.schemas.location_point import LocationPointCreate
from app.schemas.person import PersonCreate
from app.schemas.record import RecordCreate

pytestmark = pytest.mark.asyncio


async def test_create_and_get_record(async_session: AsyncSession) -> None:
    """Test creating a pass record with DB server timestamp and retrieving it by ID."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Иван Проходной"))
    location = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="КПП Записи", type=LocationType.ENTRY),
    )

    created = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person.id,
            location_id=location.id,
            is_entry=True,
            confidence_score=0.95,
            access_granted=True,
        ),
    )

    assert created.id is not None
    assert created.timestamp is not None
    assert created.person_id == person.id
    assert created.location_id == location.id
    assert created.is_entry is True
    assert created.confidence_score == pytest.approx(0.95)
    assert created.access_granted is True

    fetched = await crud_record.get(async_session, id=created.id)
    assert fetched is not None
    assert fetched.id == created.id


async def test_create_unknown_person_record(async_session: AsyncSession) -> None:
    """Test logging a denied access attempt when person_id is None."""
    location = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Турникет Охраны", type=LocationType.ENTRY),
    )

    created = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=None,
            location_id=location.id,
            is_entry=True,
            confidence_score=0.12,
            access_granted=False,
        ),
    )

    assert created.id is not None
    assert created.person_id is None
    assert created.access_granted is False


async def test_get_by_person_and_location(async_session: AsyncSession) -> None:
    """Test fetching records filtered by person_id and by location_id."""
    p1 = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник 1"))
    p2 = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник 2"))
    loc1 = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Вход 1", type=LocationType.ENTRY),
    )
    loc2 = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Станция 1", type=LocationType.WORKSTATION),
    )

    r1 = await crud_record.create(
        async_session,
        obj_in=RecordCreate(person_id=p1.id, location_id=loc1.id, is_entry=True, access_granted=True),
    )
    r2 = await crud_record.create(
        async_session,
        obj_in=RecordCreate(person_id=p1.id, location_id=loc2.id, is_entry=True, access_granted=True),
    )
    r3 = await crud_record.create(
        async_session,
        obj_in=RecordCreate(person_id=p2.id, location_id=loc1.id, is_entry=False, access_granted=True),
    )

    p1_records = await crud_record.get_by_person(async_session, person_id=p1.id)
    p1_ids = {r.id for r in p1_records}
    assert r1.id in p1_ids
    assert r2.id in p1_ids
    assert r3.id not in p1_ids

    loc1_records = await crud_record.get_by_location(async_session, location_id=loc1.id)
    loc1_ids = {r.id for r in loc1_records}
    assert r1.id in loc1_ids
    assert r3.id in loc1_ids
    assert r2.id not in loc1_ids


async def test_get_by_time_range_and_filters(async_session: AsyncSession) -> None:
    """Test querying records by time range with optional person, location, and is_entry filters."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник Времени"))
    other_person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Другой Сотрудник"))
    loc = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="КПП Временной", type=LocationType.ENTRY),
    )

    base_time = datetime(2026, 11, 29, 12, 0, 0, tzinfo=timezone.utc)
    t_before = base_time - timedelta(hours=3)
    t_in_1 = base_time - timedelta(hours=1)
    t_in_2 = base_time - timedelta(minutes=30)
    t_after = base_time + timedelta(hours=2)

    r_before = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person.id, location_id=loc.id, is_entry=True, access_granted=True, timestamp=t_before
        ),
    )
    r_in_entry = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person.id, location_id=loc.id, is_entry=True, access_granted=True, timestamp=t_in_1
        ),
    )
    r_in_exit = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person.id, location_id=loc.id, is_entry=False, access_granted=True, timestamp=t_in_2
        ),
    )
    r_in_other = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=other_person.id, location_id=loc.id, is_entry=True, access_granted=False, timestamp=t_in_2
        ),
    )
    r_after = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person.id, location_id=loc.id, is_entry=True, access_granted=True, timestamp=t_after
        ),
    )

    window_start = base_time - timedelta(hours=2)
    window_end = base_time

    # Time range only
    in_window = await crud_record.get_by_time_range(
        async_session, start_time=window_start, end_time=window_end
    )
    in_window_ids = {r.id for r in in_window}
    assert {r_in_entry.id, r_in_exit.id, r_in_other.id}.issubset(in_window_ids)
    assert r_before.id not in in_window_ids
    assert r_after.id not in in_window_ids

    # Combined filters: person + location + is_entry=True + access_granted=True
    filtered = await crud_record.get_by_time_range(
        async_session,
        start_time=window_start,
        end_time=window_end,
        person_id=person.id,
        location_id=loc.id,
        is_entry=True,
        access_granted=True,
    )
    assert [r.id for r in filtered] == [r_in_entry.id]


async def test_person_delete_sets_record_person_id_null(async_session: AsyncSession) -> None:
    """Test audit-safe ON DELETE SET NULL: deleting Person preserves Record with person_id=None."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Уволенный Сотрудник"))
    location = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="КПП Аудита", type=LocationType.ENTRY),
    )
    record = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person.id,
            location_id=location.id,
            is_entry=True,
            confidence_score=0.91,
            access_granted=True,
        ),
    )
    record_id = record.id
    location_id = location.id

    await crud_person.remove(async_session, id=person.id)
    async_session.expire_all()

    preserved_record = await crud_record.get(async_session, id=record_id)
    assert preserved_record is not None
    assert preserved_record.person_id is None
    assert preserved_record.location_id == location_id
    assert preserved_record.access_granted is True


async def test_location_delete_restricted_when_records_exist(async_session: AsyncSession) -> None:
    """Test audit-safe ON DELETE RESTRICT: deleting LocationPoint with records raises IntegrityError."""
    location = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Защищенная Точка", type=LocationType.WORKSTATION),
    )
    await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=None,
            location_id=location.id,
            is_entry=True,
            access_granted=False,
        ),
    )

    with pytest.raises(IntegrityError):
        await crud_location_point.remove(async_session, id=location.id)
    await async_session.rollback()


async def test_create_record_with_commit_false(async_session: AsyncSession) -> None:
    """Test creating a record with commit=False (flush only)."""
    location = await crud_location_point.create(
        async_session,
        obj_in=LocationPointCreate(name="Атомарный КПП", type=LocationType.ENTRY),
        commit=False,
    )
    record = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=None,
            location_id=location.id,
            is_entry=True,
            access_granted=False,
        ),
        commit=False,
    )

    assert record.id is not None
    assert record.timestamp is not None
    assert record.location_id == location.id
