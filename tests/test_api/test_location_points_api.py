"""Integration tests for /api/v1/location-points REST API endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.record import record as crud_record
from app.schemas.record import RecordCreate

pytestmark = pytest.mark.asyncio

API_PREFIX = "/api/v1/location-points"


async def test_create_get_and_duplicate_name_conflict(async_client: AsyncClient) -> None:
    """Test POST/GET /location-points/ and 409 Conflict on duplicate name."""
    create_resp = await async_client.post(
        f"{API_PREFIX}/",
        json={"name": "Главный вход", "type": "ENTRY"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["id"] is not None
    assert created["name"] == "Главный вход"
    assert created["type"] == "ENTRY"

    get_resp = await async_client.get(f"{API_PREFIX}/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created

    dup_resp = await async_client.post(
        f"{API_PREFIX}/",
        json={"name": "Главный вход", "type": "WORKSTATION"},
    )
    assert dup_resp.status_code == 409

    assert (await async_client.get(f"{API_PREFIX}/999999")).status_code == 404
    assert (
        await async_client.post(f"{API_PREFIX}/", json={"name": "", "type": "ENTRY"})
    ).status_code == 422


async def test_list_location_points_filter_and_pagination(async_client: AsyncClient) -> None:
    """Test GET /location-points/ supports location_type filter and pagination."""
    points = [
        {"name": "Вход А", "type": "ENTRY"},
        {"name": "Место 101", "type": "WORKSTATION"},
        {"name": "Место 102", "type": "WORKSTATION"},
        {"name": "Вход Б", "type": "ENTRY"},
    ]
    for point in points:
        res = await async_client.post(f"{API_PREFIX}/", json=point)
        assert res.status_code == 201

    all_resp = await async_client.get(f"{API_PREFIX}/")
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 4

    paginated = await async_client.get(f"{API_PREFIX}/", params={"skip": 1, "limit": 2})
    assert paginated.status_code == 200
    assert len(paginated.json()) == 2

    ws_resp = await async_client.get(f"{API_PREFIX}/", params={"location_type": "WORKSTATION"})
    assert ws_resp.status_code == 200
    assert [p["name"] for p in ws_resp.json()] == ["Место 101", "Место 102"]

    entry_resp = await async_client.get(f"{API_PREFIX}/", params={"location_type": "ENTRY"})
    assert entry_resp.status_code == 200
    assert [p["name"] for p in entry_resp.json()] == ["Вход А", "Вход Б"]


async def test_update_location_point_and_conflict(async_client: AsyncClient) -> None:
    """Test PATCH /location-points/{id} updates fields, allows same name, rejects duplicate."""
    p1 = (
        await async_client.post(f"{API_PREFIX}/", json={"name": "Точка 1", "type": "ENTRY"})
    ).json()
    p2 = (
        await async_client.post(f"{API_PREFIX}/", json={"name": "Точка 2", "type": "WORKSTATION"})
    ).json()

    # Updating to same name succeeds
    same_name = await async_client.patch(
        f"{API_PREFIX}/{p1['id']}",
        json={"name": "Точка 1", "type": "WORKSTATION"},
    )
    assert same_name.status_code == 200
    assert same_name.json()["type"] == "WORKSTATION"

    # Renaming to p2's existing name returns 409 Conflict
    conflict = await async_client.patch(
        f"{API_PREFIX}/{p1['id']}",
        json={"name": p2["name"]},
    )
    assert conflict.status_code == 409

    assert (
        await async_client.patch(f"{API_PREFIX}/999999", json={"name": "Ghost"})
    ).status_code == 404


async def test_delete_location_point_and_restrict_conflict(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test DELETE /location-points/{id} returns 204 when unused and 409 when Records reference it."""
    unused = (
        await async_client.post(f"{API_PREFIX}/", json={"name": "Временная точка", "type": "ENTRY"})
    ).json()
    del_unused = await async_client.delete(f"{API_PREFIX}/{unused['id']}")
    assert del_unused.status_code == 204
    assert (await async_client.delete(f"{API_PREFIX}/{unused['id']}")).status_code == 404

    used = (
        await async_client.post(f"{API_PREFIX}/", json={"name": "Точка с журналом", "type": "ENTRY"})
    ).json()
    await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=None,
            location_id=used["id"],
            is_entry=True,
            access_granted=False,
        ),
    )

    del_restricted = await async_client.delete(f"{API_PREFIX}/{used['id']}")
    assert del_restricted.status_code == 409
    assert (await async_client.get(f"{API_PREFIX}/{used['id']}")).status_code == 200
