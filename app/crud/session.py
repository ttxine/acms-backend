"""CRUD operations for Session (work and rest time-tracking) entity."""

from collections.abc import Sequence
from datetime import date, datetime
from typing import Optional
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.enums import SessionType
from app.models.session import Session
from app.schemas.session import SessionCreate, SessionUpdate


class CRUDSession(CRUDBase[Session, SessionCreate, SessionUpdate]):
    """Specialized CRUD operations for employee work and rest Sessions."""

    def __init__(self) -> None:
        """Initialize with Session model."""
        super().__init__(Session)

    async def get_active_session(
        self,
        db: AsyncSession,
        *,
        person_id: int,
        session_type: Optional[SessionType] = None,
    ) -> Optional[Session]:
        """Fetch currently active (open, end_time IS NULL) session for a person."""
        statement = select(self.model).where(
            self.model.person_id == person_id,
            self.model.end_time.is_(None),
        )
        if session_type is not None:
            statement = statement.where(self.model.type == session_type)

        statement = statement.order_by(self.model.start_time.desc(), self.model.id.desc())
        result = await db.execute(statement)
        return result.scalars().first()

    async def get_sessions_by_date(
        self,
        db: AsyncSession,
        *,
        work_date: date,
        person_id: Optional[int] = None,
        session_type: Optional[SessionType] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Session]:
        """Fetch sessions for a specific work_date with optional person and type filters."""
        statement = select(self.model).where(self.model.work_date == work_date)

        if person_id is not None:
            statement = statement.where(self.model.person_id == person_id)
        if session_type is not None:
            statement = statement.where(self.model.type == session_type)

        statement = (
            statement.order_by(self.model.start_time.asc(), self.model.id.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_sessions_in_interval(
        self,
        db: AsyncSession,
        *,
        person_id: int,
        start_time: datetime,
        end_time: datetime,
    ) -> Sequence[Session]:
        """Fetch sessions overlapping the [start_time, end_time) interval."""
        statement = (
            select(self.model)
            .where(
                self.model.person_id == person_id,
                self.model.start_time < end_time,
                or_(
                    self.model.end_time.is_(None),
                    self.model.end_time > start_time,
                ),
            )
            .order_by(self.model.start_time.asc(), self.model.id.asc())
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_multi_filtered(
        self,
        db: AsyncSession,
        *,
        work_date: Optional[date] = None,
        person_id: Optional[int] = None,
        session_type: Optional[SessionType] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Session]:
        """Fetch sessions matching any combination of optional work_date, person, and type filters."""
        statement = select(self.model)

        if work_date is not None:
            statement = statement.where(self.model.work_date == work_date)
        if person_id is not None:
            statement = statement.where(self.model.person_id == person_id)
        if session_type is not None:
            statement = statement.where(self.model.type == session_type)

        statement = (
            statement.order_by(self.model.start_time.asc(), self.model.id.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(statement)
        return result.scalars().all()


session = CRUDSession()
