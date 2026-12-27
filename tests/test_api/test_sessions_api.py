"""Integration tests for /api/v1/sessions REST API endpoints."""

from datetime import date, datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.session import session as crud_session
from app.models.enums import SessionType
from app.schemas.session import SessionCreate

pytestmark = pytest.mark.asyncio

PERSONS_PREFIX = "/api/v1/persons"
SESSIONS_PREFIX = "/api/v1/sessions"


async def _create_person(client: AsyncClient, full_name: str) -> dict:
    resp = await client.post(
        f"{PERSONS_PREFIX}/",
        json={"full_name": full_name, "department": "IT", "is_active": True},
    )
    assert resp.status_code == 201
    return resp.json()


async def test_list_and_get_sessions_with_filters(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test GET /sessions/ filtering by work_date, person_id, session_type and GET /sessions/{id}."""
    p1 = await _create_person(async_client, "Сотрудник Сессия 1")
    p2 = await _create_person(async_client, "Сотрудник Сессия 2")

    d1 = date(2026, 12, 10)
    d2 = date(2026, 12, 11)

    s1 = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p1["id"],
            work_date=d1,
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 10, 13, 0, tzinfo=timezone.utc),
        ),
    )
    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p1["id"],
            work_date=d1,
            type=SessionType.REST,
            start_time=datetime(2026, 12, 10, 13, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 10, 14, 0, tzinfo=timezone.utc),
        ),
    )
    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=p2["id"],
            work_date=d2,
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc),
        ),
    )

    all_resp = await async_client.get(f"{SESSIONS_PREFIX}/")
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 3

    by_date_type = await async_client.get(
        f"{SESSIONS_PREFIX}/",
        params={"work_date": d1.isoformat(), "person_id": p1["id"], "session_type": "WORK"},
    )
    assert by_date_type.status_code == 200
    assert [s["id"] for s in by_date_type.json()] == [s1.id]

    get_resp = await async_client.get(f"{SESSIONS_PREFIX}/{s1.id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == s1.id

    assert (await async_client.get(f"{SESSIONS_PREFIX}/999999")).status_code == 404


async def test_active_session_and_manual_close(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test GET /sessions/active/{person_id} and POST /sessions/{session_id}/close."""
    emp = await _create_person(async_client, "Активный Сотрудник")

    # Missing person -> 404
    assert (await async_client.get(f"{SESSIONS_PREFIX}/active/999999")).status_code == 404

    # No active session yet -> 200 null
    none_active = await async_client.get(f"{SESSIONS_PREFIX}/active/{emp['id']}")
    assert none_active.status_code == 200
    assert none_active.json() is None

    t_start = datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc)
    t_end = datetime(2026, 12, 15, 17, 0, tzinfo=timezone.utc)
    active = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp["id"],
            work_date=date(2026, 12, 15),
            type=SessionType.WORK,
            start_time=t_start,
        ),
    )

    active_resp = await async_client.get(f"{SESSIONS_PREFIX}/active/{emp['id']}")
    assert active_resp.status_code == 200
    assert active_resp.json()["id"] == active.id

    # Invalid end_time earlier than start_time -> 409 Conflict
    early_close = await async_client.post(
        f"{SESSIONS_PREFIX}/{active.id}/close",
        json={"end_time": (t_start - timedelta(minutes=10)).isoformat()},
    )
    assert early_close.status_code == 409

    # Valid explicit close -> 200
    closed_resp = await async_client.post(
        f"{SESSIONS_PREFIX}/{active.id}/close",
        json={"end_time": t_end.isoformat()},
    )
    assert closed_resp.status_code == 200
    assert closed_resp.json()["end_time"] is not None

    # Already closed -> 409 Conflict
    repeat_close = await async_client.post(f"{SESSIONS_PREFIX}/{active.id}/close")
    assert repeat_close.status_code == 409

    # Non-existent session -> 404
    assert (await async_client.post(f"{SESSIONS_PREFIX}/999999/close")).status_code == 404


async def test_session_summary_endpoint(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test GET /sessions/summary/{person_id} for single day, range, and error cases."""
    emp = await _create_person(async_client, "Сводка Сотрудник")
    d1 = date(2026, 12, 12)
    d2 = date(2026, 12, 13)

    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp["id"],
            work_date=d1,
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc),
        ),
    )
    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp["id"],
            work_date=d1,
            type=SessionType.REST,
            start_time=datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 12, 14, 0, tzinfo=timezone.utc),
        ),
    )
    await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=emp["id"],
            work_date=d2,
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc),
        ),
    )

    day_resp = await async_client.get(
        f"{SESSIONS_PREFIX}/summary/{emp['id']}",
        params={"work_date": d1.isoformat()},
    )
    assert day_resp.status_code == 200
    day_data = day_resp.json()
    assert day_data["work_seconds"] == 14400
    assert day_data["rest_seconds"] == 3600
    assert day_data["total_presence_seconds"] == 18000
    assert day_data["current_status"] == "OUTSIDE"

    range_resp = await async_client.get(
        f"{SESSIONS_PREFIX}/summary/{emp['id']}",
        params={"start_date": d1.isoformat(), "end_date": d2.isoformat()},
    )
    assert range_resp.status_code == 200
    range_data = range_resp.json()
    assert range_data["work_seconds"] == 21600
    assert range_data["rest_seconds"] == 3600
    assert range_data["total_presence_seconds"] == 25200

    # Invalid range -> 400
    bad_range = await async_client.get(
        f"{SESSIONS_PREFIX}/summary/{emp['id']}",
        params={"start_date": d2.isoformat(), "end_date": d1.isoformat()},
    )
    assert bad_range.status_code == 400

    # Missing person -> 404
    missing_person = await async_client.get(
        f"{SESSIONS_PREFIX}/summary/999999",
        params={"work_date": d1.isoformat()},
    )
    assert missing_person.status_code == 404
