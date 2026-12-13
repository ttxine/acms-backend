"""Integration tests for AttendanceService business logic."""

from datetime import date, datetime, timedelta, timezone
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.location_point import location_point as crud_location
from app.crud.person import person as crud_person
from app.crud.record import record as crud_record
from app.crud.session import session as crud_session
from app.models.enums import LocationType, SessionType
from app.schemas.location_point import LocationPointCreate
from app.schemas.person import PersonCreate
from app.schemas.record import RecordCreate
from app.schemas.session import SessionCreate
from app.services.attendance import (
    AttendanceService,
    EntityNotFoundError,
    InvalidDateRangeError,
    InvalidSessionStateError,
)

pytestmark = pytest.mark.asyncio


async def _create_person_and_locations(async_session: AsyncSession, suffix: str = "1"):
    """Helper to create an active employee, an ENTRY gate, and a WORKSTATION."""
    emp = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name=f"Тест Сотрудник {suffix}", department="IT", is_active=True),
    )
    entry_gate = await crud_location.create(
        async_session,
        obj_in=LocationPointCreate(name=f"Турникет {suffix}", type=LocationType.ENTRY),
    )
    workstation = await crud_location.create(
        async_session,
        obj_in=LocationPointCreate(name=f"Стол {suffix}", type=LocationType.WORKSTATION),
    )
    return emp, entry_gate, workstation


async def test_attendance_full_workday_state_transitions(async_session: AsyncSession) -> None:
    """Test ENTRY->REST, WORKSTATION->WORK, WORKSTATION exit->REST, ENTRY exit->closed."""
    service = AttendanceService()
    emp, entry_gate, workstation = await _create_person_and_locations(async_session, "full")
    day = date(2026, 12, 10)

    t1 = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 10, 9, 15, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 12, 10, 13, 0, 0, tzinfo=timezone.utc)
    t4 = datetime(2026, 12, 10, 14, 0, 0, tzinfo=timezone.utc)
    t5 = datetime(2026, 12, 10, 18, 0, 0, tzinfo=timezone.utc)

    # 1. ENTRY enter -> opens REST
    r1 = await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=entry_gate.id,
            is_entry=True,
            confidence_score=0.95,
            access_granted=True,
            timestamp=t1,
        ),
    )
    assert r1.access_granted is True
    active = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert active is not None
    assert active.type == SessionType.REST
    assert active.start_time == t1
    assert active.work_date == day

    # 2. WORKSTATION enter -> closes REST at t2, opens WORK at t2
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=workstation.id,
            is_entry=True,
            confidence_score=0.96,
            access_granted=True,
            timestamp=t2,
        ),
    )
    active = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert active is not None
    assert active.type == SessionType.WORK
    assert active.start_time == t2

    # 3. WORKSTATION exit -> closes WORK at t3, opens REST at t3
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=workstation.id,
            is_entry=False,
            confidence_score=0.94,
            access_granted=True,
            timestamp=t3,
        ),
    )
    active = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert active is not None
    assert active.type == SessionType.REST
    assert active.start_time == t3

    # 4. WORKSTATION enter -> closes REST at t4, opens WORK at t4
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=workstation.id,
            is_entry=True,
            confidence_score=0.97,
            access_granted=True,
            timestamp=t4,
        ),
    )
    active = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert active is not None
    assert active.type == SessionType.WORK
    assert active.start_time == t4

    # 5. ENTRY exit -> closes WORK at t5, no active session left
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=entry_gate.id,
            is_entry=False,
            confidence_score=0.98,
            access_granted=True,
            timestamp=t5,
        ),
    )
    assert await crud_session.get_active_session(async_session, person_id=emp.id) is None

    sessions = await crud_session.get_sessions_by_date(async_session, work_date=day, person_id=emp.id)
    assert [(s.type, s.start_time, s.end_time) for s in sessions] == [
        (SessionType.REST, t1, t2),
        (SessionType.WORK, t2, t3),
        (SessionType.REST, t3, t4),
        (SessionType.WORK, t4, t5),
    ]


async def test_attendance_idempotency_and_exit_without_active(async_session: AsyncSession) -> None:
    """Test duplicate same-state scans keep the open session and exit with no active session succeeds."""
    service = AttendanceService()
    emp, entry_gate, workstation = await _create_person_and_locations(async_session, "idem")
    day = date(2026, 12, 10)

    t0 = datetime(2026, 12, 10, 8, 50, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 10, 9, 5, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 12, 10, 9, 30, 0, tzinfo=timezone.utc)
    t4 = datetime(2026, 12, 10, 9, 35, 0, tzinfo=timezone.utc)

    # Exit without active session -> logs Record cleanly, no session created
    r0 = await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=entry_gate.id,
            is_entry=False,
            access_granted=True,
            timestamp=t0,
        ),
    )
    assert r0.id is not None
    assert await crud_session.get_active_session(async_session, person_id=emp.id) is None

    # Double ENTRY enter -> single REST session starting at t1
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=entry_gate.id,
            is_entry=True,
            access_granted=True,
            timestamp=t1,
        ),
    )
    first_rest = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert first_rest is not None

    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=entry_gate.id,
            is_entry=True,
            access_granted=True,
            timestamp=t2,
        ),
    )
    after_dup_rest = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert after_dup_rest is not None
    assert after_dup_rest.id == first_rest.id
    assert after_dup_rest.start_time == t1

    # Double WORKSTATION enter -> single WORK session starting at t3
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=workstation.id,
            is_entry=True,
            access_granted=True,
            timestamp=t3,
        ),
    )
    first_work = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert first_work is not None

    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=workstation.id,
            is_entry=True,
            access_granted=True,
            timestamp=t4,
        ),
    )
    after_dup_work = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert after_dup_work is not None
    assert after_dup_work.id == first_work.id
    assert after_dup_work.start_time == t3

    sessions = await crud_session.get_sessions_by_date(async_session, work_date=day, person_id=emp.id)
    assert len(sessions) == 2


async def test_attendance_stale_session_rollover_across_days(async_session: AsyncSession) -> None:
    """Test stale active session from a previous work_date closes at new event ts before transition."""
    service = AttendanceService()
    emp, entry_gate, workstation = await _create_person_and_locations(async_session, "stale")

    yesterday = date(2026, 12, 9)
    today = date(2026, 12, 10)
    t_yesterday = datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)
    t_today_in = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    t_today_work = datetime(2026, 12, 10, 9, 10, 0, tzinfo=timezone.utc)

    # Left open WORK session from yesterday
    stale_work = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp.id,
            work_date=yesterday,
            type=SessionType.WORK,
            start_time=t_yesterday,
        ),
    )

    # Employee scans ENTRY enter today -> stale WORK closed at t_today_in, new REST opened
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=entry_gate.id,
            is_entry=True,
            access_granted=True,
            timestamp=t_today_in,
        ),
    )

    refreshed_stale = await crud_session.get(async_session, stale_work.id)
    assert refreshed_stale is not None
    assert refreshed_stale.end_time == t_today_in

    active = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert active is not None
    assert active.work_date == today
    assert active.type == SessionType.REST
    assert active.start_time == t_today_in

    # Also test WORKSTATION enter directly on next day when stale REST exists
    tomorrow = date(2026, 12, 11)
    t_tomorrow_work = datetime(2026, 12, 11, 9, 0, 0, tzinfo=timezone.utc)
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp.id,
            location_id=workstation.id,
            is_entry=True,
            access_granted=True,
            timestamp=t_tomorrow_work,
        ),
    )
    active_tomorrow = await crud_session.get_active_session(async_session, person_id=emp.id)
    assert active_tomorrow is not None
    assert active_tomorrow.work_date == tomorrow
    assert active_tomorrow.type == SessionType.WORK

    # Unused variable guard for clarity
    assert t_today_work > t_today_in


async def test_attendance_denied_unknown_and_inactive_person(async_session: AsyncSession) -> None:
    """Test unknown person, denied access, and inactive employee forced denial leave sessions untouched."""
    service = AttendanceService()
    active_emp, entry_gate, workstation = await _create_person_and_locations(async_session, "sec")
    inactive_emp = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name="Уволенный Сотрудник", is_active=False),
    )

    t1 = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 10, 9, 5, 0, tzinfo=timezone.utc)

    # Unknown stranger (person_id=None)
    r_unknown = await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=None,
            location_id=entry_gate.id,
            is_entry=True,
            confidence_score=0.32,
            access_granted=False,
            timestamp=t1,
        ),
    )
    assert r_unknown.person_id is None
    assert r_unknown.access_granted is False

    # Denied scan for active person -> does not open session
    r_denied = await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=active_emp.id,
            location_id=entry_gate.id,
            is_entry=True,
            confidence_score=0.45,
            access_granted=False,
            timestamp=t1,
        ),
    )
    assert r_denied.access_granted is False
    assert await crud_session.get_active_session(async_session, person_id=active_emp.id) is None

    # Inactive person even when client sends access_granted=True -> forced False, no session!
    r_inactive = await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=inactive_emp.id,
            location_id=workstation.id,
            is_entry=True,
            confidence_score=0.99,
            access_granted=True,
            timestamp=t2,
        ),
    )
    assert r_inactive.person_id == inactive_emp.id
    assert r_inactive.access_granted is False
    assert await crud_session.get_active_session(async_session, person_id=inactive_emp.id) is None


async def test_attendance_process_record_errors_and_atomicity(async_session: AsyncSession) -> None:
    """Test missing entities raise EntityNotFoundError and chronological errors roll back Record."""
    service = AttendanceService()
    emp, entry_gate, workstation = await _create_person_and_locations(async_session, "err")
    emp_id = emp.id
    entry_gate_id = entry_gate.id
    workstation_id = workstation.id

    with pytest.raises(EntityNotFoundError):
        await service.process_record(
            async_session,
            record_in=RecordCreate(
                person_id=emp_id,
                location_id=999999,
                is_entry=True,
                access_granted=True,
            ),
        )

    with pytest.raises(EntityNotFoundError):
        await service.process_record(
            async_session,
            record_in=RecordCreate(
                person_id=999999,
                location_id=entry_gate_id,
                is_entry=True,
                access_granted=True,
            ),
        )

    t_later = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)
    t_earlier = datetime(2026, 12, 10, 11, 0, 0, tzinfo=timezone.utc)
    await service.process_record(
        async_session,
        record_in=RecordCreate(
            person_id=emp_id,
            location_id=entry_gate_id,
            is_entry=True,
            access_granted=True,
            timestamp=t_later,
        ),
    )

    with pytest.raises(InvalidSessionStateError):
        await service.process_record(
            async_session,
            record_in=RecordCreate(
                person_id=emp_id,
                location_id=workstation_id,
                is_entry=True,
                access_granted=True,
                timestamp=t_earlier,
            ),
        )

    # Atomic rollback check: invalid transition must NOT persist the second Record
    records = await crud_record.get_by_person(async_session, person_id=emp_id)
    assert len(records) == 1


async def test_close_session_manually(async_session: AsyncSession) -> None:
    """Test manual session closing, validation errors, and already-closed error."""
    service = AttendanceService()
    emp = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Ручное Закрытие"))
    t_start = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    t_end = datetime(2026, 12, 10, 17, 30, 0, tzinfo=timezone.utc)

    active = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp.id,
            work_date=date(2026, 12, 10),
            type=SessionType.WORK,
            start_time=t_start,
        ),
    )

    with pytest.raises(InvalidSessionStateError):
        await service.close_session(
            async_session,
            session_id=active.id,
            end_time=t_start - timedelta(minutes=5),
        )

    closed = await service.close_session(async_session, session_id=active.id, end_time=t_end)
    assert closed.end_time == t_end

    with pytest.raises(InvalidSessionStateError):
        await service.close_session(async_session, session_id=active.id, end_time=t_end)

    with pytest.raises(EntityNotFoundError):
        await service.close_session(async_session, session_id=999999)


async def test_get_person_summary_calculation_and_clipping(async_session: AsyncSession) -> None:
    """Test work/rest/presence summary, active session live time, and interval clipping."""
    service = AttendanceService()
    emp = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Аналитика Сотрудник"))

    # Day 1 closed sessions + Day 2 overnight/active session
    d1 = date(2026, 12, 10)
    d2 = date(2026, 12, 11)

    # 30m REST (09:00 - 09:30)
    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp.id,
            work_date=d1,
            type=SessionType.REST,
            start_time=datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 10, 9, 30, 0, tzinfo=timezone.utc),
        ),
    )
    # 3h30m WORK (09:30 - 13:00)
    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp.id,
            work_date=d1,
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 10, 9, 30, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 10, 13, 0, 0, tzinfo=timezone.utc),
        ),
    )
    # 2h active WORK spanning from 23:00 on d1 into d2 (end_time=None)
    active = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp.id,
            work_date=d1,
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 10, 23, 0, 0, tzinfo=timezone.utc),
        ),
    )

    now = datetime(2026, 12, 11, 2, 0, 0, tzinfo=timezone.utc)

    # Summary strictly for Day 1: 30m REST + (3h30m + 1h before midnight) WORK = 4h30m WORK
    summary_d1 = await service.get_person_summary(
        async_session,
        person_id=emp.id,
        start_date=d1,
        end_date=d1,
        now=now,
    )
    assert summary_d1.person_id == emp.id
    assert summary_d1.rest_seconds == 1800
    assert summary_d1.work_seconds == 16200  # (3.5 + 1.0) * 3600
    assert summary_d1.total_presence_seconds == 18000
    assert summary_d1.current_status == "WORK"
    assert summary_d1.active_session is not None
    assert summary_d1.active_session.id == active.id

    # Summary strictly for Day 2 up to 02:00 UTC: only 2h from midnight to 02:00
    summary_d2 = await service.get_person_summary(
        async_session,
        person_id=emp.id,
        start_date=d2,
        end_date=d2,
        now=now,
    )
    assert summary_d2.rest_seconds == 0
    assert summary_d2.work_seconds == 7200
    assert summary_d2.total_presence_seconds == 7200

    # Multi-day summary (d1..d2)
    summary_both = await service.get_person_summary(
        async_session,
        person_id=emp.id,
        start_date=d1,
        end_date=d2,
        now=now,
    )
    assert summary_both.rest_seconds == 1800
    assert summary_both.work_seconds == 16200 + 7200
    assert summary_both.total_presence_seconds == 1800 + 16200 + 7200

    # Close session -> current_status becomes OUTSIDE
    await service.close_session(async_session, session_id=active.id, end_time=now)
    summary_closed = await service.get_person_summary(
        async_session,
        person_id=emp.id,
        start_date=d2,
        end_date=d2,
        now=now,
    )
    assert summary_closed.current_status == "OUTSIDE"
    assert summary_closed.active_session is None

    with pytest.raises(EntityNotFoundError):
        await service.get_person_summary(async_session, person_id=999999, start_date=d1)

    with pytest.raises(InvalidDateRangeError):
        await service.get_person_summary(async_session, person_id=emp.id, start_date=d2, end_date=d1)
