"""REST API endpoints for work/rest Session tracking and attendance summaries."""

from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, Body, HTTPException, Query, status

from app.api.dependencies import AttendanceSvc, DbSession
from app.crud.person import person as crud_person
from app.crud.session import session as crud_session
from app.models.enums import SessionType
from app.schemas.session import (
    AttendanceSummaryResponse,
    SessionCloseRequest,
    SessionResponse,
)
from app.services.attendance import (
    EntityNotFoundError,
    InvalidDateRangeError,
    InvalidSessionStateError,
)

router = APIRouter()


@router.get("/", response_model=list[SessionResponse])
async def list_sessions(
    db: DbSession,
    work_date: Optional[date] = Query(None, description="Filter by UTC work_date"),
    person_id: Optional[int] = Query(None),
    session_type: Optional[SessionType] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> list[SessionResponse]:
    """List work and rest sessions with optional date, employee, and type filters."""
    items = await crud_session.get_multi_filtered(
        db,
        work_date=work_date,
        person_id=person_id,
        session_type=session_type,
        skip=skip,
        limit=limit,
    )
    return [SessionResponse.model_validate(item) for item in items]


@router.get("/active/{person_id}", response_model=Optional[SessionResponse])
async def get_active_session(
    person_id: int,
    db: DbSession,
) -> Optional[SessionResponse]:
    """Return the employee's currently active (open) session, or null if outside."""
    emp = await crud_person.get(db, person_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found")
    active = await crud_session.get_active_session(db, person_id=person_id)
    if active is None:
        return None
    return SessionResponse.model_validate(active)


@router.get("/summary/{person_id}", response_model=AttendanceSummaryResponse)
async def get_person_summary(
    person_id: int,
    db: DbSession,
    service: AttendanceSvc,
    work_date: Optional[date] = Query(None, description="Single UTC date shortcut"),
    start_date: Optional[date] = Query(None, description="Inclusive start UTC date"),
    end_date: Optional[date] = Query(None, description="Inclusive end UTC date"),
) -> AttendanceSummaryResponse:
    """Return aggregated WORK, REST, and total presence seconds over a UTC date range."""
    if work_date is not None:
        effective_start = work_date
        effective_end = work_date
    else:
        effective_start = start_date or datetime.now(timezone.utc).date()
        effective_end = end_date or effective_start

    try:
        return await service.get_person_summary(
            db,
            person_id=person_id,
            start_date=effective_start,
            end_date=effective_end,
        )
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{session_id}/close", response_model=SessionResponse)
async def close_session(
    session_id: int,
    db: DbSession,
    service: AttendanceSvc,
    payload: Optional[SessionCloseRequest] = Body(default=None),
) -> SessionResponse:
    """Manually close an active (open) session."""
    end_time = payload.end_time if payload is not None else None
    try:
        closed = await service.close_session(db, session_id=session_id, end_time=end_time)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidSessionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return SessionResponse.model_validate(closed)


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: int,
    db: DbSession,
) -> SessionResponse:
    """Retrieve a single session by ID."""
    db_session = await crud_session.get(db, session_id)
    if db_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return SessionResponse.model_validate(db_session)
