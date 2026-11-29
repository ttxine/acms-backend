"""Integration tests for Session CRUD operations and lifecycle management."""

from datetime import date, datetime, timedelta, timezone
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.person import person as crud_person
from app.crud.session import session as crud_session
from app.models.enums import SessionType
from app.schemas.person import PersonCreate
from app.schemas.session import SessionCreate, SessionUpdate

pytestmark = pytest.mark.asyncio


async def test_create_and_get_session(async_session: AsyncSession) -> None:
    """Test creating a work session and retrieving it by ID."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Алексей Сессия"))
    start = datetime(2026, 11, 29, 9, 0, 0, tzinfo=timezone.utc)

    created = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=person.id,
            work_date=date(2026, 11, 29),
            type=SessionType.WORK,
            start_time=start,
        ),
    )

    assert created.id is not None
    assert created.person_id == person.id
    assert created.work_date == date(2026, 11, 29)
    assert created.type == SessionType.WORK
    assert created.start_time == start
    assert created.end_time is None

    fetched = await crud_session.get(async_session, id=created.id)
    assert fetched is not None
    assert fetched.id == created.id


async def test_session_lifecycle_open_and_close(async_session: AsyncSession) -> None:
    """Test full session lifecycle: open WORK -> verify active -> close -> open REST."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Мария Таймтрекинг"))
    work_day = date(2026, 11, 29)
    t_work_start = datetime(2026, 11, 29, 9, 0, 0, tzinfo=timezone.utc)
    t_work_end = datetime(2026, 11, 29, 13, 0, 0, tzinfo=timezone.utc)
    t_rest_start = t_work_end

    # Initially no active session
    assert await crud_session.get_active_session(async_session, person_id=person.id) is None

    # 1. Open WORK session
    work_session = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=person.id,
            work_date=work_day,
            type=SessionType.WORK,
            start_time=t_work_start,
        ),
    )

    active = await crud_session.get_active_session(async_session, person_id=person.id)
    assert active is not None
    assert active.id == work_session.id
    assert active.type == SessionType.WORK

    # 2. Close WORK session
    closed_work = await crud_session.update(
        async_session,
        db_obj=work_session,
        obj_in=SessionUpdate(end_time=t_work_end),
    )
    assert closed_work.end_time == t_work_end

    # No active session after closing
    assert await crud_session.get_active_session(async_session, person_id=person.id) is None

    # 3. Open REST session
    rest_session = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=person.id,
            work_date=work_day,
            type=SessionType.REST,
            start_time=t_rest_start,
        ),
    )

    assert (
        await crud_session.get_active_session(
            async_session, person_id=person.id, session_type=SessionType.WORK
        )
        is None
    )
    active_rest = await crud_session.get_active_session(
        async_session, person_id=person.id, session_type=SessionType.REST
    )
    assert active_rest is not None
    assert active_rest.id == rest_session.id


async def test_get_sessions_by_date_and_filters(async_session: AsyncSession) -> None:
    """Test querying sessions by work_date with optional person_id and session_type filters."""
    p1 = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник Смены 1"))
    p2 = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник Смены 2"))

    d_prev = date(2026, 11, 28)
    d_curr = date(2026, 11, 29)

    s_prev = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p1.id,
            work_date=d_prev,
            type=SessionType.WORK,
            start_time=datetime(2026, 11, 28, 9, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc),
        ),
    )
    s_curr_p1_rest = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p1.id,
            work_date=d_curr,
            type=SessionType.REST,
            start_time=datetime(2026, 11, 29, 13, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 11, 29, 14, 0, tzinfo=timezone.utc),
        ),
    )
    s_curr_p1_work = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p1.id,
            work_date=d_curr,
            type=SessionType.WORK,
            start_time=datetime(2026, 11, 29, 9, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 11, 29, 13, 0, tzinfo=timezone.utc),
        ),
    )
    s_curr_p2_work = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p2.id,
            work_date=d_curr,
            type=SessionType.WORK,
            start_time=datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc),
        ),
    )

    # All sessions on d_curr ordered chronologically by start_time
    all_curr = await crud_session.get_sessions_by_date(async_session, work_date=d_curr)
    all_curr_ids = [s.id for s in all_curr]
    assert s_prev.id not in all_curr_ids
    assert {s_curr_p1_work.id, s_curr_p2_work.id, s_curr_p1_rest.id}.issubset(set(all_curr_ids))

    # Filtered by person p1 on d_curr -> ordered chronologically (work 09:00 then rest 13:00)
    p1_curr = await crud_session.get_sessions_by_date(
        async_session, work_date=d_curr, person_id=p1.id
    )
    assert [s.id for s in p1_curr] == [s_curr_p1_work.id, s_curr_p1_rest.id]

    # Filtered by person p1 + type WORK
    p1_curr_work = await crud_session.get_sessions_by_date(
        async_session, work_date=d_curr, person_id=p1.id, session_type=SessionType.WORK
    )
    assert [s.id for s in p1_curr_work] == [s_curr_p1_work.id]


async def test_cascade_delete_person_removes_sessions(async_session: AsyncSession) -> None:
    """Test that deleting a person cascades to remove all their tracked sessions."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Удаляемый с сессиями"))
    s1 = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=person.id,
            work_date=date(2026, 11, 29),
            type=SessionType.WORK,
            start_time=datetime(2026, 11, 29, 9, 0, tzinfo=timezone.utc),
        ),
    )
    s1_id = s1.id

    await crud_person.remove(async_session, id=person.id)
    async_session.expire_all()

    assert await crud_session.get(async_session, id=s1_id) is None


async def test_create_session_with_commit_false(async_session: AsyncSession) -> None:
    """Test creating a session with commit=False (flush only)."""
    person = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name="Атомарная Сессия"),
        commit=False,
    )
    start = datetime(2026, 11, 29, 8, 30, tzinfo=timezone.utc)
    created = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=person.id,
            work_date=date(2026, 11, 29),
            type=SessionType.WORK,
            start_time=start,
            end_time=start + timedelta(hours=2),
        ),
        commit=False,
    )

    assert created.id is not None
    assert created.person_id == person.id
