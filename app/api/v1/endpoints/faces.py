"""REST API endpoints for Face biometrics management and vector recognition."""

from fastapi import APIRouter, HTTPException, Response, status

from app.api.dependencies import DbSession
from app.crud.face import face as crud_face
from app.crud.person import person as crud_person
from app.schemas.face import (
    FaceCreate,
    FaceRecognizeMatch,
    FaceRecognizeRequest,
    FaceResponse,
)

router = APIRouter()


@router.post("/", response_model=FaceResponse, status_code=status.HTTP_201_CREATED)
async def create_face(
    payload: FaceCreate,
    db: DbSession,
) -> FaceResponse:
    """Register a new 512-dim biometric face embedding for an employee."""
    emp = await crud_person.get(db, payload.person_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    created = await crud_face.create(db, obj_in=payload)
    return FaceResponse.model_validate(created)


@router.get("/person/{person_id}", response_model=list[FaceResponse])
async def list_faces_by_person(
    person_id: int,
    db: DbSession,
) -> list[FaceResponse]:
    """List all registered face embeddings for a specific employee."""
    emp = await crud_person.get(db, person_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    faces = await crud_face.get_by_person_id(db, person_id=person_id)
    return [FaceResponse.model_validate(item) for item in faces]


@router.post("/recognize", response_model=list[FaceRecognizeMatch])
async def recognize_face(
    payload: FaceRecognizeRequest,
    db: DbSession,
) -> list[FaceRecognizeMatch]:
    """Find nearest matching employee face embeddings using pgvector cosine distance."""
    matches = await crud_face.search_by_embedding(
        db,
        embedding=payload.embedding,
        limit=payload.limit,
        threshold=payload.threshold,
    )
    if not matches:
        return []

    person_ids = list({face_obj.person_id for face_obj, _ in matches})
    persons = await crud_person.get_by_ids(db, person_ids=person_ids)
    persons_by_id = {emp.id: emp for emp in persons}

    results: list[FaceRecognizeMatch] = []
    for face_obj, distance in matches:
        emp = persons_by_id.get(face_obj.person_id)
        if emp is None:
            continue
        clamped_distance = max(0.0, min(2.0, distance))
        confidence_score = max(0.0, min(1.0, 1.0 - clamped_distance))
        results.append(
            FaceRecognizeMatch(
                face_id=face_obj.id,
                person_id=emp.id,
                full_name=emp.full_name,
                department=emp.department,
                is_active=emp.is_active,
                distance=clamped_distance,
                confidence_score=confidence_score,
            )
        )
    return results


@router.get("/{face_id}", response_model=FaceResponse)
async def get_face(
    face_id: int,
    db: DbSession,
) -> FaceResponse:
    """Retrieve a single biometric face record by ID."""
    db_face = await crud_face.get(db, face_id)
    if db_face is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Face not found")
    return FaceResponse.model_validate(db_face)


@router.delete("/{face_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_face(
    face_id: int,
    db: DbSession,
) -> Response:
    """Delete a biometric face record by ID."""
    deleted = await crud_face.remove(db, id=face_id)
    if deleted is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Face not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
