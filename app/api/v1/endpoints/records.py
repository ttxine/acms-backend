"""REST API endpoints for immutable access log Records."""

from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import AttendanceSvc, DbSession
from app.crud.record import record as crud_record
from app.schemas.record import RecordCreate, RecordResponse
from app.services.attendance import EntityNotFoundError, InvalidSessionStateError

router = APIRouter()


@router.post("/", response_model=RecordResponse, status_code=status.HTTP_201_CREATED)
async def create_record(
    payload: RecordCreate,
    db: DbSession,
    service: AttendanceSvc,
) -> RecordResponse:
    """Register an access event and atomically apply AttendanceService session transitions."""
    try:
        created = await service.process_record(db, record_in=payload)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidSessionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return RecordResponse.model_validate(created)


@router.get("/", response_model=list[RecordResponse])
async def list_records(
    db: DbSession,
    start_time: Optional[datetime] = Query(None, description="Inclusive start timestamp (UTC)"),
    end_time: Optional[datetime] = Query(None, description="Inclusive end timestamp (UTC)"),
    person_id: Optional[int] = Query(None),
    location_id: Optional[int] = Query(None),
    is_entry: Optional[bool] = Query(None),
    access_granted: Optional[bool] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> list[RecordResponse]:
    """List access log records with optional time range and domain filters."""
    if start_time is not None and end_time is not None and start_time > end_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_time cannot be later than end_time",
        )

    items = await crud_record.get_multi_filtered(
        db,
        start_time=start_time,
        end_time=end_time,
        person_id=person_id,
        location_id=location_id,
        is_entry=is_entry,
        access_granted=access_granted,
        skip=skip,
        limit=limit,
    )
    return [RecordResponse.model_validate(item) for item in items]


@router.get("/{record_id}", response_model=RecordResponse)
async def get_record(
    record_id: int,
    db: DbSession,
) -> RecordResponse:
    """Retrieve a single access log record by ID."""
    db_record = await crud_record.get(db, record_id)
    if db_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
    return RecordResponse.model_validate(db_record)
