"""Integration tests for /api/v1/persons REST API endpoints."""

from datetime import date, datetime, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.face import face as crud_face
from app.crud.location_point import location_point as crud_location
from app.crud.record import record as crud_record
from app.crud.session import session as crud_session
from app.models.enums import LocationType, SessionType
from app.schemas.face import FaceCreate
from app.schemas.location_point import LocationPointCreate
from app.schemas.record import RecordCreate
from app.schemas.session import SessionCreate

pytestmark = pytest.mark.asyncio

API_PREFIX = "/api/v1/persons"


async def test_create_and_get_person(async_client: AsyncClient) -> None:
    """Test POST /persons/ creates an employee and GET /persons/{id} retrieves it."""
    response = await async_client.post(
        f"{API_PREFIX}/",
        json={"full_name": "Иван Петров", "department": "Security"},
    )
    assert response.status_code == 201
    created = response.json()
    assert created["id"] is not None
    assert created["full_name"] == "Иван Петров"
    assert created["department"] == "Security"
    assert created["is_active"] is True

    get_resp = await async_client.get(f"{API_PREFIX}/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created


async def test_create_person_validation_error(async_client: AsyncClient) -> None:
    """Test POST /persons/ rejects invalid empty full_name with 422."""
    response = await async_client.post(
        f"{API_PREFIX}/",
        json={"full_name": ""},
    )
    assert response.status_code == 422


async def test_list_persons_filters_and_pagination(async_client: AsyncClient) -> None:
    """Test GET /persons/ supports combined is_active, department, skip, and limit filters."""
    payloads = [
        {"full_name": "Алиса IT", "department": "IT", "is_active": True},
        {"full_name": "Борис IT Inactive", "department": "IT", "is_active": False},
        {"full_name": "Виктор HR", "department": "HR", "is_active": True},
        {"full_name": "Галина IT", "department": "IT", "is_active": True},
    ]
    for payload in payloads:
        res = await async_client.post(f"{API_PREFIX}/", json=payload)
        assert res.status_code == 201

    all_resp = await async_client.get(f"{API_PREFIX}/")
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 4

    paginated = await async_client.get(f"{API_PREFIX}/", params={"skip": 1, "limit": 2})
    assert paginated.status_code == 200
    assert len(paginated.json()) == 2

    active_only = await async_client.get(f"{API_PREFIX}/", params={"is_active": False})
    assert active_only.status_code == 200
    assert [p["full_name"] for p in active_only.json()] == ["Борис IT Inactive"]

    dept_only = await async_client.get(f"{API_PREFIX}/", params={"department": "HR"})
    assert dept_only.status_code == 200
    assert [p["full_name"] for p in dept_only.json()] == ["Виктор HR"]

    combined = await async_client.get(
        f"{API_PREFIX}/",
        params={"department": "IT", "is_active": True},
    )
    assert combined.status_code == 200
    assert [p["full_name"] for p in combined.json()] == ["Алиса IT", "Галина IT"]


async def test_update_person_and_not_found(async_client: AsyncClient) -> None:
    """Test PATCH /persons/{id} partially updates fields and returns 404 when missing."""
    create_resp = await async_client.post(
        f"{API_PREFIX}/",
        json={"full_name": "Дмитрий Соколов", "department": "Ops", "is_active": True},
    )
    assert create_resp.status_code == 201
    person_id = create_resp.json()["id"]

    patch_resp = await async_client.patch(
        f"{API_PREFIX}/{person_id}",
        json={"department": "R&D", "is_active": False},
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["full_name"] == "Дмитрий Соколов"
    assert updated["department"] == "R&D"
    assert updated["is_active"] is False

    assert (await async_client.get(f"{API_PREFIX}/999999")).status_code == 404
    assert (
        await async_client.patch(f"{API_PREFIX}/999999", json={"department": "None"})
    ).status_code == 404


async def test_delete_person_audit_safe_fks_and_not_found(
    async_client: AsyncClient,
    async_session: AsyncSession,
) -> None:
    """Test DELETE /persons/{id} cascades Face/Session and sets Record.person_id to NULL."""
    create_resp = await async_client.post(
        f"{API_PREFIX}/",
        json={"full_name": "Елена Аудит", "department": "QA"},
    )
    assert create_resp.status_code == 201
    person_id = create_resp.json()["id"]

    face = await crud_face.create(
        async_session,
        obj_in=FaceCreate(person_id=person_id, embedding=[0.1] * 512),
    )
    face_id = face.id

    sess = await crud_session.create(
        async_session,
        obj_in=SessionCreate(
            person_id=person_id,
            work_date=date(2026, 12, 20),
            type=SessionType.WORK,
            start_time=datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc),
        ),
    )
    session_id = sess.id

    location = await crud_location.create(
        async_session,
        obj_in=LocationPointCreate(name="Турникет Persons Test", type=LocationType.ENTRY),
    )
    rec = await crud_record.create(
        async_session,
        obj_in=RecordCreate(
            person_id=person_id,
            location_id=location.id,
            is_entry=True,
            confidence_score=0.92,
            access_granted=True,
        ),
    )
    record_id = rec.id

    del_resp = await async_client.delete(f"{API_PREFIX}/{person_id}")
    assert del_resp.status_code == 204

    assert (await async_client.get(f"{API_PREFIX}/{person_id}")).status_code == 404
    assert (await async_client.delete(f"{API_PREFIX}/{person_id}")).status_code == 404

    async_session.expire_all()
    assert await crud_face.get(async_session, face_id) is None
    assert await crud_session.get(async_session, session_id) is None

    kept_record = await crud_record.get(async_session, record_id)
    assert kept_record is not None
    assert kept_record.person_id is None
