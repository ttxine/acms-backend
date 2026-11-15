"""Integration tests for Face CRUD operations and biometric vector similarity search."""

import math
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.face import face as crud_face
from app.crud.person import person as crud_person
from app.schemas.face import FaceCreate
from app.schemas.person import PersonCreate

pytestmark = pytest.mark.asyncio


def create_unit_vector(primary_axis: int, angle_offset: float = 0.0) -> list[float]:
    """
    Generate a normalized 512-dimensional unit vector.

    Args:
        primary_axis: The main coordinate axis index (0..511).
        angle_offset: Offset on the adjacent coordinate axis to vary angle/distance.

    Returns:
        A unit-length list of 512 floats.
    """
    vec = [0.0] * 512
    vec[primary_axis % 512] = 1.0 - angle_offset
    if angle_offset > 0:
        vec[(primary_axis + 1) % 512] = angle_offset
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec]


async def test_create_and_get_face(async_session: AsyncSession) -> None:
    """Test creating a face biometric embedding and retrieving it by ID."""
    person = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name="Биометрический Пользователь 1", department="Security"),
    )

    vector = create_unit_vector(primary_axis=0)
    face_in = FaceCreate(person_id=person.id, embedding=vector)
    created_face = await crud_face.create(async_session, obj_in=face_in)

    assert created_face.id is not None
    assert created_face.person_id == person.id
    assert created_face.created_at is not None

    fetched_face = await crud_face.get(async_session, id=created_face.id)
    assert fetched_face is not None
    assert fetched_face.id == created_face.id
    assert fetched_face.person_id == person.id

    # Verify vector dimension and numerical precision
    assert len(fetched_face.embedding) == 512
    for actual, expected in zip(fetched_face.embedding, vector):
        assert math.isclose(actual, expected, abs_tol=1e-5)


async def test_get_by_person_id(async_session: AsyncSession) -> None:
    """Test fetching all biometric face templates belonging to a specific person."""
    person_a = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник А"))
    person_b = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Сотрудник Б"))

    # Person A has 2 face templates (e.g., different angles or lighting conditions)
    v_a1 = create_unit_vector(primary_axis=10)
    v_a2 = create_unit_vector(primary_axis=10, angle_offset=0.1)
    # Person B has 1 face template
    v_b1 = create_unit_vector(primary_axis=20)

    f_a1 = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person_a.id, embedding=v_a1))
    f_a2 = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person_a.id, embedding=v_a2))
    f_b1 = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person_b.id, embedding=v_b1))

    faces_a = await crud_face.get_by_person_id(async_session, person_id=person_a.id)
    faces_b = await crud_face.get_by_person_id(async_session, person_id=person_b.id)

    faces_a_ids = [f.id for f in faces_a]
    faces_b_ids = [f.id for f in faces_b]

    assert len(faces_a) == 2
    assert f_a1.id in faces_a_ids
    assert f_a2.id in faces_a_ids
    assert f_b1.id not in faces_a_ids

    assert len(faces_b) == 1
    assert f_b1.id in faces_b_ids


async def test_remove_face(async_session: AsyncSession) -> None:
    """Test removing a single face biometric template."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Тест Удаления Лица"))
    vector = create_unit_vector(primary_axis=5)
    face = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vector))

    face_id = face.id
    removed = await crud_face.remove(async_session, id=face_id)
    assert removed is not None
    assert removed.id == face_id

    fetched = await crud_face.get(async_session, id=face_id)
    assert fetched is None

    # Person must still exist
    person_still_exists = await crud_person.get(async_session, id=person.id)
    assert person_still_exists is not None


async def test_cascade_delete_person_removes_faces(async_session: AsyncSession) -> None:
    """Test that deleting a person cascades to delete all their biometric faces (GDPR / data cleanup)."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Удаляемый со всеми лицами"))
    f1 = await crud_face.create(
        async_session,
        obj_in=FaceCreate(person_id=person.id, embedding=create_unit_vector(primary_axis=1)),
    )
    f2 = await crud_face.create(
        async_session,
        obj_in=FaceCreate(person_id=person.id, embedding=create_unit_vector(primary_axis=2)),
    )

    f1_id = f1.id
    f2_id = f2.id

    # Delete the person
    await crud_person.remove(async_session, id=person.id)
    async_session.expire_all()

    # Both faces must be automatically removed by ON DELETE CASCADE
    assert await crud_face.get(async_session, id=f1_id) is None
    assert await crud_face.get(async_session, id=f2_id) is None


async def test_search_by_embedding_exact_match(async_session: AsyncSession) -> None:
    """Test biometric search finds the exact matching face with near-zero cosine distance."""
    person_target = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Целевой Сотрудник"))
    person_other = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Другой Сотрудник"))

    vec_target = create_unit_vector(primary_axis=100)
    vec_other = create_unit_vector(primary_axis=200)

    face_target = await crud_face.create(
        async_session,
        obj_in=FaceCreate(person_id=person_target.id, embedding=vec_target),
    )
    await crud_face.create(
        async_session,
        obj_in=FaceCreate(person_id=person_other.id, embedding=vec_other),
    )

    # Search with the exact vector of target person
    results = await crud_face.search_by_embedding(
        async_session,
        embedding=vec_target,
        limit=1,
    )

    assert len(results) == 1
    matched_face, distance = results[0]
    assert matched_face.id == face_target.id
    assert matched_face.person_id == person_target.id
    # Exact match cosine distance should be ~0.0
    assert distance < 1e-4


async def test_search_by_embedding_similarity_ranking(async_session: AsyncSession) -> None:
    """Test biometric search correctly ranks candidates in ascending order of cosine distance."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Ранжируемый"))

    query_vec = create_unit_vector(primary_axis=50, angle_offset=0.0)
    # Candidate 1: very close (slight angle offset -> distance ~ 0.006)
    vec_close = create_unit_vector(primary_axis=50, angle_offset=0.1)
    # Candidate 2: moderate distance (angle offset -> distance ~ 0.25)
    vec_mid = create_unit_vector(primary_axis=50, angle_offset=0.5)
    # Candidate 3: orthogonal (different axis -> distance = 1.0)
    vec_far = create_unit_vector(primary_axis=60, angle_offset=0.0)

    face_close = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec_close))
    face_mid = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec_mid))
    face_far = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec_far))

    results = await crud_face.search_by_embedding(
        async_session,
        embedding=query_vec,
        limit=3,
    )

    assert len(results) == 3

    # Ranking must be strictly ascending by distance: close, mid, far
    res_faces = [r[0] for r in results]
    res_distances = [r[1] for r in results]

    assert res_faces[0].id == face_close.id
    assert res_faces[1].id == face_mid.id
    assert res_faces[2].id == face_far.id

    assert res_distances[0] < res_distances[1] < res_distances[2]
    assert res_distances[0] < 0.05
    assert math.isclose(res_distances[2], 1.0, abs_tol=1e-3)


async def test_search_by_embedding_threshold_cutoff(async_session: AsyncSession) -> None:
    """Test FaceID recognition threshold filtering: candidates with distance > threshold are excluded."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Пороговый Тест"))

    query_vec = create_unit_vector(primary_axis=80, angle_offset=0.0)
    # Close match within typical FaceID threshold (distance ~ 0.006 < 0.2)
    vec_match = create_unit_vector(primary_axis=80, angle_offset=0.1)
    # Distant face that must be rejected (distance ~ 0.25 > 0.2)
    vec_no_match = create_unit_vector(primary_axis=80, angle_offset=0.5)

    face_match = await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec_match))
    await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec_no_match))

    # Strict FaceID threshold = 0.20
    results = await crud_face.search_by_embedding(
        async_session,
        embedding=query_vec,
        limit=10,
        threshold=0.20,
    )

    assert len(results) == 1
    matched_face, distance = results[0]
    assert matched_face.id == face_match.id
    assert distance <= 0.20


async def test_search_by_embedding_unknown_face_rejected(async_session: AsyncSession) -> None:
    """Test that an unrecognized stranger's face vector returns no matches when threshold is applied."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Зарегистрированный Сотрудник"))
    vec_known = create_unit_vector(primary_axis=30)
    await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec_known))

    # Stranger query vector (orthogonal to registered face, distance = 1.0)
    vec_stranger = create_unit_vector(primary_axis=99)

    # FaceID recognition with threshold 0.35
    results = await crud_face.search_by_embedding(
        async_session,
        embedding=vec_stranger,
        limit=5,
        threshold=0.35,
    )

    # Must reject unauthorized stranger
    assert len(results) == 0


async def test_search_by_embedding_limit(async_session: AsyncSession) -> None:
    """Test that limit parameter restricts the number of returned nearest faces."""
    person = await crud_person.create(async_session, obj_in=PersonCreate(full_name="Лимит Результатов"))
    query_vec = create_unit_vector(primary_axis=70)

    # Create 4 similar faces
    for i in range(4):
        vec = create_unit_vector(primary_axis=70, angle_offset=0.02 * (i + 1))
        await crud_face.create(async_session, obj_in=FaceCreate(person_id=person.id, embedding=vec))

    results = await crud_face.search_by_embedding(
        async_session,
        embedding=query_vec,
        limit=2,
    )

    assert len(results) == 2


async def test_create_face_with_commit_false(async_session: AsyncSession) -> None:
    """Test creating a face within an atomic multi-step transaction (commit=False)."""
    person = await crud_person.create(
        async_session,
        obj_in=PersonCreate(full_name="Атомарная Биометрия"),
        commit=False,
    )
    vector = create_unit_vector(primary_axis=15)
    face = await crud_face.create(
        async_session,
        obj_in=FaceCreate(person_id=person.id, embedding=vector),
        commit=False,
    )

    assert face.id is not None
    assert face.person_id == person.id
