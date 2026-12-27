"""Integration tests for /api/v1/faces REST API endpoints and vector recognition."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio

PERSONS_PREFIX = "/api/v1/persons"
FACES_PREFIX = "/api/v1/faces"


def _basis_vector(index: int) -> list[float]:
    """Create a 512-dim unit basis vector with 1.0 at the given index."""
    vec = [0.0] * 512
    vec[index] = 1.0
    return vec


def _mixed_vector(i: int, w_i: float, j: int, w_j: float) -> list[float]:
    """Create a 512-dim vector with two non-zero components."""
    vec = [0.0] * 512
    vec[i] = w_i
    vec[j] = w_j
    return vec


async def _create_person(
    client: AsyncClient,
    full_name: str,
    department: str = "IT",
    is_active: bool = True,
) -> dict:
    resp = await client.post(
        f"{PERSONS_PREFIX}/",
        json={"full_name": full_name, "department": department, "is_active": is_active},
    )
    assert resp.status_code == 201
    return resp.json()


async def test_create_list_get_and_delete_face(async_client: AsyncClient) -> None:
    """Test full CRUD lifecycle for face embeddings and 404/422 error cases."""
    emp = await _create_person(async_client, "Анна Биометрия", "Security")
    vec = _basis_vector(0)

    create_resp = await async_client.post(
        f"{FACES_PREFIX}/",
        json={"person_id": emp["id"], "embedding": vec},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["id"] is not None
    assert created["person_id"] == emp["id"]
    assert len(created["embedding"]) == 512
    assert "created_at" in created

    get_resp = await async_client.get(f"{FACES_PREFIX}/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == created["id"]

    by_person = await async_client.get(f"{FACES_PREFIX}/person/{emp['id']}")
    assert by_person.status_code == 200
    assert [f["id"] for f in by_person.json()] == [created["id"]]

    # Non-existent person or face -> 404
    assert (
        await async_client.post(
            f"{FACES_PREFIX}/",
            json={"person_id": 999999, "embedding": vec},
        )
    ).status_code == 404
    assert (await async_client.get(f"{FACES_PREFIX}/person/999999")).status_code == 404
    assert (await async_client.get(f"{FACES_PREFIX}/999999")).status_code == 404

    # Invalid embedding dimension -> 422
    assert (
        await async_client.post(
            f"{FACES_PREFIX}/",
            json={"person_id": emp["id"], "embedding": [0.1, 0.2]},
        )
    ).status_code == 422

    # Delete face
    del_resp = await async_client.delete(f"{FACES_PREFIX}/{created['id']}")
    assert del_resp.status_code == 204
    assert (await async_client.get(f"{FACES_PREFIX}/{created['id']}")).status_code == 404
    assert (await async_client.delete(f"{FACES_PREFIX}/{created['id']}")).status_code == 404


async def test_recognize_face_ranking_confidence_and_inactive_flag(
    async_client: AsyncClient,
) -> None:
    """Test POST /faces/recognize ranks candidates, computes confidence_score, and exposes is_active."""
    emp_close = await _create_person(async_client, "Близкий Кандидат", "R&D", is_active=True)
    emp_far = await _create_person(async_client, "Далёкий Кандидат", "Ops", is_active=False)

    f_close = (
        await async_client.post(
            f"{FACES_PREFIX}/",
            json={"person_id": emp_close["id"], "embedding": _mixed_vector(0, 0.9, 1, 0.1)},
        )
    ).json()
    f_far = (
        await async_client.post(
            f"{FACES_PREFIX}/",
            json={"person_id": emp_far["id"], "embedding": _basis_vector(1)},
        )
    ).json()

    query = _basis_vector(0)

    # Default limit=1 returns only closest match
    top1_resp = await async_client.post(
        f"{FACES_PREFIX}/recognize",
        json={"embedding": query},
    )
    assert top1_resp.status_code == 200
    top1 = top1_resp.json()
    assert len(top1) == 1
    assert top1[0]["face_id"] == f_close["id"]
    assert top1[0]["person_id"] == emp_close["id"]
    assert top1[0]["full_name"] == "Близкий Кандидат"
    assert top1[0]["department"] == "R&D"
    assert top1[0]["is_active"] is True
    assert 0.0 <= top1[0]["distance"] < 0.05
    assert top1[0]["confidence_score"] == pytest.approx(1.0 - top1[0]["distance"], abs=1e-6)

    # limit=2 returns both ordered by ascending distance, exposing is_active=False on emp_far
    top2_resp = await async_client.post(
        f"{FACES_PREFIX}/recognize",
        json={"embedding": query, "limit": 2},
    )
    assert top2_resp.status_code == 200
    top2 = top2_resp.json()
    assert [m["face_id"] for m in top2] == [f_close["id"], f_far["id"]]
    assert top2[1]["is_active"] is False
    assert top2[1]["distance"] == pytest.approx(1.0, abs=1e-5)
    assert top2[1]["confidence_score"] == pytest.approx(0.0, abs=1e-5)

    # Optional threshold filters out distant match
    filtered_resp = await async_client.post(
        f"{FACES_PREFIX}/recognize",
        json={"embedding": query, "limit": 2, "threshold": 0.2},
    )
    assert filtered_resp.status_code == 200
    filtered = filtered_resp.json()
    assert [m["face_id"] for m in filtered] == [f_close["id"]]


async def test_recognize_face_empty_db_and_validation(async_client: AsyncClient) -> None:
    """Test POST /faces/recognize returns [] when no faces exist and 422 on invalid input."""
    empty_resp = await async_client.post(
        f"{FACES_PREFIX}/recognize",
        json={"embedding": _basis_vector(5), "limit": 3},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []

    bad_dim = await async_client.post(
        f"{FACES_PREFIX}/recognize",
        json={"embedding": [0.1] * 10},
    )
    assert bad_dim.status_code == 422

    bad_limit = await async_client.post(
        f"{FACES_PREFIX}/recognize",
        json={"embedding": _basis_vector(0), "limit": 0},
    )
    assert bad_limit.status_code == 422
