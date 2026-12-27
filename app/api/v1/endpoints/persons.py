"""REST API endpoints for managing Person (employee) entities."""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.dependencies import DbSession
from app.crud.person import person as crud_person
from app.schemas.person import PersonCreate, PersonResponse, PersonUpdate

router = APIRouter()


@router.get("/", response_model=list[PersonResponse])
async def list_persons(
    db: DbSession,
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    department: Optional[str] = Query(None, description="Filter by department"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> list[PersonResponse]:
    """List employees with optional status, department, and pagination filters."""
    items = await crud_person.get_multi_filtered(
        db,
        is_active=is_active,
        department=department,
        skip=skip,
        limit=limit,
    )
    return [PersonResponse.model_validate(item) for item in items]


@router.post("/", response_model=PersonResponse, status_code=status.HTTP_201_CREATED)
async def create_person(
    payload: PersonCreate,
    db: DbSession,
) -> PersonResponse:
    """Create a new employee record."""
    created = await crud_person.create(db, obj_in=payload)
    return PersonResponse.model_validate(created)


@router.get("/{person_id}", response_model=PersonResponse)
async def get_person(
    person_id: int,
    db: DbSession,
) -> PersonResponse:
    """Retrieve a single employee by ID."""
    db_person = await crud_person.get(db, person_id)
    if db_person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return PersonResponse.model_validate(db_person)


@router.patch("/{person_id}", response_model=PersonResponse)
async def update_person(
    person_id: int,
    payload: PersonUpdate,
    db: DbSession,
) -> PersonResponse:
    """Partially update an existing employee."""
    db_person = await crud_person.get(db, person_id)
    if db_person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    updated = await crud_person.update(db, db_obj=db_person, obj_in=payload)
    return PersonResponse.model_validate(updated)


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_person(
    person_id: int,
    db: DbSession,
) -> Response:
    """Hard delete an employee (cascades Face/Session, sets Record.person_id to NULL)."""
    deleted = await crud_person.remove(db, id=person_id)
    if deleted is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
