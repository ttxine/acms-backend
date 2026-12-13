"""Attendance business logic: access event processing, session lifecycle, and summaries."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.location_point import location_point as crud_location_point
from app.crud.person import person as crud_person
from app.crud.record import record as crud_record
from app.crud.session import session as crud_session
from app.models.enums import LocationType, SessionType
from app.models.record import Record
from app.models.session import Session
from app.schemas.record import RecordCreate
from app.schemas.session import AttendanceSummaryResponse, SessionCreate, SessionResponse, SessionUpdate


class EntityNotFoundError(LookupError):
    """Raised when a referenced domain entity does not exist."""

    def __init__(self, entity: str, entity_id: Any) -> None:
        self.entity = entity
        self.entity_id = entity_id
        super().__init__(f"{entity} with id={entity_id} not found")


class InvalidSessionStateError(ValueError):
    """Raised when a session state transition or close request violates invariants."""


class InvalidDateRangeError(ValueError):
    """Raised when a requested reporting date range is invalid."""


_TRANSITION_TABLE: dict[tuple[LocationType, bool], Optional[SessionType]] = {
    (LocationType.ENTRY, True): SessionType.REST,
    (LocationType.WORKSTATION, True): SessionType.WORK,
    (LocationType.WORKSTATION, False): SessionType.REST,
    (LocationType.ENTRY, False): None,
}


def _normalize_utc(dt: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AttendanceService:
    """Service coordinating access log persistence, session state machine, and time summaries."""

    async def process_record(
        self,
        db: AsyncSession,
        *,
        record_in: RecordCreate,
    ) -> Record:
        """Persist an access Record and atomically update the employee's active Session."""
        location = await crud_location_point.get(db, record_in.location_id)
        if location is None:
            raise EntityNotFoundError("LocationPoint", record_in.location_id)

        record_data = record_in.model_dump()
        if record_in.person_id is not None:
            emp = await crud_person.get(db, record_in.person_id)
            if emp is None:
                raise EntityNotFoundError("Person", record_in.person_id)
            if not emp.is_active:
                # Deactivated employees are never granted access or allowed to change sessions
                record_data["access_granted"] = False

        try:
            created_record = await crud_record.create(db, obj_in=record_data, commit=False)
            if created_record.access_granted and created_record.person_id is not None:
                event_time = _normalize_utc(created_record.timestamp)
                await self._apply_session_transition(
                    db,
                    person_id=created_record.person_id,
                    location_type=location.type,
                    is_entry=created_record.is_entry,
                    event_time=event_time,
                )

            await db.commit()
            await db.refresh(created_record)
            return created_record
        except Exception:
            await db.rollback()
            raise

    async def _apply_session_transition(
        self,
        db: AsyncSession,
        *,
        person_id: int,
        location_type: LocationType,
        is_entry: bool,
        event_time: datetime,
    ) -> None:
        """Apply ENTRY/WORKSTATION state transitions and handle stale day rollovers."""
        event_date = event_time.date()
        active = await crud_session.get_active_session(db, person_id=person_id)

        if active is not None:
            if event_time < _normalize_utc(active.start_time):
                raise InvalidSessionStateError(
                    "Record timestamp cannot be earlier than the active session start_time"
                )
            if active.work_date != event_date:
                # Close stale session from a previous work_date before evaluating today's event
                await crud_session.update(
                    db,
                    db_obj=active,
                    obj_in=SessionUpdate(end_time=event_time),
                    commit=False,
                )
                active = None

        target_type = _TRANSITION_TABLE[(location_type, is_entry)]
        if target_type is None:
            if active is not None:
                await crud_session.update(
                    db,
                    db_obj=active,
                    obj_in=SessionUpdate(end_time=event_time),
                    commit=False,
                )
            return

        if active is not None and active.type == target_type:
            # Idempotent repeat scan for the same target state
            return

        if active is not None:
            await crud_session.update(
                db,
                db_obj=active,
                obj_in=SessionUpdate(end_time=event_time),
                commit=False,
            )

        await crud_session.create(
            db,
            obj_in=SessionCreate(
                person_id=person_id,
                work_date=event_date,
                type=target_type,
                start_time=event_time,
            ),
            commit=False,
        )

    async def close_session(
        self,
        db: AsyncSession,
        *,
        session_id: int,
        end_time: Optional[datetime] = None,
    ) -> Session:
        """Manually close an open session with an explicit or current UTC timestamp."""
        db_session = await crud_session.get(db, session_id)
        if db_session is None:
            raise EntityNotFoundError("Session", session_id)
        if db_session.end_time is not None:
            raise InvalidSessionStateError("Session is already closed")

        close_ts = _normalize_utc(end_time) if end_time is not None else datetime.now(timezone.utc)
        if close_ts < _normalize_utc(db_session.start_time):
            raise InvalidSessionStateError("end_time cannot be earlier than start_time")

        return await crud_session.update(
            db,
            db_obj=db_session,
            obj_in=SessionUpdate(end_time=close_ts),
            commit=True,
        )

    async def get_person_summary(
        self,
        db: AsyncSession,
        *,
        person_id: int,
        start_date: date,
        end_date: Optional[date] = None,
        now: Optional[datetime] = None,
    ) -> AttendanceSummaryResponse:
        """Calculate clipped WORK, REST, and total presence seconds for a person over a date range."""
        effective_end_date = end_date or start_date
        if start_date > effective_end_date:
            raise InvalidDateRangeError("start_date cannot be after end_date")

        emp = await crud_person.get(db, person_id)
        if emp is None:
            raise EntityNotFoundError("Person", person_id)

        range_start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        range_end = datetime.combine(effective_end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
        effective_now = _normalize_utc(now) if now is not None else datetime.now(timezone.utc)

        sessions = await crud_session.get_sessions_in_interval(
            db,
            person_id=person_id,
            start_time=range_start,
            end_time=range_end,
        )

        work_td = timedelta()
        rest_td = timedelta()
        for sess in sessions:
            sess_start = _normalize_utc(sess.start_time)
            sess_end = _normalize_utc(sess.end_time) if sess.end_time is not None else effective_now
            clipped_start = max(sess_start, range_start)
            clipped_end = min(sess_end, range_end)
            if clipped_end > clipped_start:
                delta = clipped_end - clipped_start
                if sess.type == SessionType.WORK:
                    work_td += delta
                else:
                    rest_td += delta

        active = await crud_session.get_active_session(db, person_id=person_id)
        current_status = active.type.value if active is not None else "OUTSIDE"
        work_seconds = int(work_td.total_seconds())
        rest_seconds = int(rest_td.total_seconds())

        return AttendanceSummaryResponse(
            person_id=person_id,
            start_date=start_date,
            end_date=effective_end_date,
            work_seconds=work_seconds,
            rest_seconds=rest_seconds,
            total_presence_seconds=work_seconds + rest_seconds,
            current_status=current_status,  # type: ignore[arg-type]
            active_session=SessionResponse.model_validate(active) if active is not None else None,
        )


attendance_service = AttendanceService()
