"""Integration tests for /api/v1/records REST API endpoints."""

from datetime import datetime, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.session import session as crud_session
from app.models.enums import SessionType

pytestmark = pytest.mark.asyncio

PERSONS_PREFIX = "/api/v1/persons"
LOCATIONS_PREFIX = "/api/v1/location-points"
RECORDS_PREFIX = "/api/v1/records"


async def _setup_entities(client: AsyncClient, suffix: str = "1") -> tuple[dict, dict, dict]:
    emp = (
        await client.post(
            f"{PERSONS_PREFIX}/",
            json={"full_name": f"Сотрудник Запись {suffix}", "department": "IT", "is_active": True},
        )
    ).json()
    entry_gate = (
        await client.post(
            f"{LOCATIONS_PREFIX}/",
            json={"name": f"Вход Records {suffix}", "type": "ENTRY"},
        )
    ).json()
    workstation = (
        await client.post(
            f"{LOCATIONS_PREFIX}/",
            json={"name": f"Место Records {suffix}", "type": "WORKSTATION"},
        )
    ).json()
    return emp, entry_gate, workstation


async def test_post_record_triggers_attendance_session_transitions(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test POST /records/ persists access log and atomically transitions Session via service."""
    emp, entry_gate, workstation = await _setup_entities(async_client, "flow")
    t1 = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 20, 9, 10, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 12, 20, 18, 0, 0, tzinfo=timezone.utc)

    r1 = await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": emp["id"],
            "location_id": entry_gate["id"],
            "is_entry": True,
            "confidence_score": 0.95,
            "access_granted": True,
            "timestamp": t1.isoformat(),
        },
    )
    assert r1.status_code == 201
    created_r1 = r1.json()
    assert created_r1["access_granted"] is True

    active = await crud_session.get_active_session(async_session, person_id=emp["id"])
    assert active is not None
    assert active.type == SessionType.REST

    r2 = await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": emp["id"],
            "location_id": workstation["id"],
            "is_entry": True,
            "confidence_score": 0.97,
            "access_granted": True,
            "timestamp": t2.isoformat(),
        },
    )
    assert r2.status_code == 201
    active = await crud_session.get_active_session(async_session, person_id=emp["id"])
    assert active is not None
    assert active.type == SessionType.WORK

    r3 = await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": emp["id"],
            "location_id": entry_gate["id"],
            "is_entry": False,
            "confidence_score": 0.96,
            "access_granted": True,
            "timestamp": t3.isoformat(),
        },
    )
    assert r3.status_code == 201
    assert await crud_session.get_active_session(async_session, person_id=emp["id"]) is None

    get_resp = await async_client.get(f"{RECORDS_PREFIX}/{created_r1['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == created_r1["id"]


async def test_post_record_inactive_person_forced_denied_and_error_codes(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test inactive person denial override, 404 on missing FK entities, and 409 on bad timestamp."""
    active_emp, entry_gate, workstation = await _setup_entities(async_client, "err")
    inactive_emp = (
        await async_client.post(
            f"{PERSONS_PREFIX}/",
            json={"full_name": "Заблокированный", "is_active": False},
        )
    ).json()

    forced_deny = await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": inactive_emp["id"],
            "location_id": entry_gate["id"],
            "is_entry": True,
            "confidence_score": 0.99,
            "access_granted": True,
        },
    )
    assert forced_deny.status_code == 201
    assert forced_deny.json()["access_granted"] is False
    assert await crud_session.get_active_session(async_session, person_id=inactive_emp["id"]) is None

    # Unknown person / missing location / missing record -> 404
    assert (
        await async_client.post(
            f"{RECORDS_PREFIX}/",
            json={"person_id": 999999, "location_id": entry_gate["id"], "is_entry": True, "access_granted": True},
        )
    ).status_code == 404
    assert (
        await async_client.post(
            f"{RECORDS_PREFIX}/",
            json={"person_id": active_emp["id"], "location_id": 999999, "is_entry": True, "access_granted": True},
        )
    ).status_code == 404
    assert (await async_client.get(f"{RECORDS_PREFIX}/999999")).status_code == 404

    # Out-of-order timestamp earlier than active session start_time -> 409 Conflict
    t_later = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)
    t_earlier = datetime(2026, 12, 20, 11, 0, 0, tzinfo=timezone.utc)
    assert (
        await async_client.post(
            f"{RECORDS_PREFIX}/",
            json={
                "person_id": active_emp["id"],
                "location_id": entry_gate["id"],
                "is_entry": True,
                "access_granted": True,
                "timestamp": t_later.isoformat(),
            },
        )
    ).status_code == 201
    bad_order = await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": active_emp["id"],
            "location_id": workstation["id"],
            "is_entry": True,
            "access_granted": True,
            "timestamp": t_earlier.isoformat(),
        },
    )
    assert bad_order.status_code == 409


async def test_list_records_filters_and_immutability(async_client: AsyncClient) -> None:
    """Test GET /records/ filtering and verify PATCH/DELETE are not allowed on audit log."""
    emp, entry_gate, workstation = await _setup_entities(async_client, "flt")

    t1 = datetime(2026, 12, 20, 8, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)

    r1 = (
        await async_client.post(
            f"{RECORDS_PREFIX}/",
            json={
                "person_id": emp["id"],
                "location_id": entry_gate["id"],
                "is_entry": True,
                "access_granted": True,
                "timestamp": t1.isoformat(),
            },
        )
    ).json()
    await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": emp["id"],
            "location_id": workstation["id"],
            "is_entry": True,
            "access_granted": True,
            "timestamp": t2.isoformat(),
        },
    )
    await async_client.post(
        f"{RECORDS_PREFIX}/",
        json={
            "person_id": None,
            "location_id": entry_gate["id"],
            "is_entry": True,
            "access_granted": False,
            "timestamp": t3.isoformat(),
        },
    )

    by_range = await async_client.get(
        f"{RECORDS_PREFIX}/",
        params={"start_time": t1.isoformat(), "end_time": t2.isoformat()},
    )
    assert by_range.status_code == 200
    assert len(by_range.json()) == 2

    denied_only = await async_client.get(f"{RECORDS_PREFIX}/", params={"access_granted": False})
    assert denied_only.status_code == 200
    assert len(denied_only.json()) == 1
    assert denied_only.json()[0]["person_id"] is None

    by_loc = await async_client.get(f"{RECORDS_PREFIX}/", params={"location_id": workstation["id"]})
    assert by_loc.status_code == 200
    assert len(by_loc.json()) == 1

    bad_range = await async_client.get(
        f"{RECORDS_PREFIX}/",
        params={"start_time": t3.isoformat(), "end_time": t1.isoformat()},
    )
    assert bad_range.status_code == 400

    # Audit log is immutable: PATCH and DELETE are rejected with 405 Method Not Allowed
    assert (
        await async_client.patch(f"{RECORDS_PREFIX}/{r1['id']}", json={"access_granted": False})
    ).status_code == 405
    assert (await async_client.delete(f"{RECORDS_PREFIX}/{r1['id']}")).status_code == 405
