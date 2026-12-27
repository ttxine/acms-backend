"""CRUD operations for Record (access log event) entity."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.record import Record
from app.schemas.record import RecordCreate, RecordUpdate


class CRUDRecord(CRUDBase[Record, RecordCreate, RecordUpdate]):
    """Specialized CRUD operations for access and security pass Records."""

    def __init__(self) -> None:
        """Initialize with Record model."""
        super().__init__(Record)

    async def create(
        self,
        db: AsyncSession,
        *,
        obj_in: RecordCreate | dict[str, Any],
        commit: bool = True,
    ) -> Record:
        """Create a pass record, letting PostgreSQL populate timestamp when omitted or None."""
        obj_in_data = obj_in.model_dump() if isinstance(obj_in, BaseModel) else dict(obj_in)
        if obj_in_data.get("timestamp") is None:
            obj_in_data.pop("timestamp", None)
        return await super().create(db, obj_in=obj_in_data, commit=commit)

    async def get_by_person(
        self,
        db: AsyncSession,
        *,
        person_id: int,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Record]:
        """Fetch access records for a specific person ordered by newest first."""
        statement = (
            select(self.model)
            .where(self.model.person_id == person_id)
            .order_by(self.model.timestamp.desc(), self.model.id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_by_location(
        self,
        db: AsyncSession,
        *,
        location_id: int,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Record]:
        """Fetch access records for a specific location point ordered by newest first."""
        statement = (
            select(self.model)
            .where(self.model.location_id == location_id)
            .order_by(self.model.timestamp.desc(), self.model.id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_by_time_range(
        self,
        db: AsyncSession,
        *,
        start_time: datetime,
        end_time: datetime,
        person_id: Optional[int] = None,
        location_id: Optional[int] = None,
        is_entry: Optional[bool] = None,
        access_granted: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Record]:
        """Fetch records within [start_time, end_time] with optional domain filters."""
        statement = select(self.model).where(
            self.model.timestamp >= start_time,
            self.model.timestamp <= end_time,
        )

        if person_id is not None:
            statement = statement.where(self.model.person_id == person_id)
        if location_id is not None:
            statement = statement.where(self.model.location_id == location_id)
        if is_entry is not None:
            statement = statement.where(self.model.is_entry == is_entry)
        if access_granted is not None:
            statement = statement.where(self.model.access_granted == access_granted)

        statement = (
            statement.order_by(self.model.timestamp.desc(), self.model.id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_multi_filtered(
        self,
        db: AsyncSession,
        *,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        person_id: Optional[int] = None,
        location_id: Optional[int] = None,
        is_entry: Optional[bool] = None,
        access_granted: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Record]:
        """Fetch records matching any combination of optional time and domain filters."""
        statement = select(self.model)

        if start_time is not None:
            statement = statement.where(self.model.timestamp >= start_time)
        if end_time is not None:
            statement = statement.where(self.model.timestamp <= end_time)
        if person_id is not None:
            statement = statement.where(self.model.person_id == person_id)
        if location_id is not None:
            statement = statement.where(self.model.location_id == location_id)
        if is_entry is not None:
            statement = statement.where(self.model.is_entry == is_entry)
        if access_granted is not None:
            statement = statement.where(self.model.access_granted == access_granted)

        statement = (
            statement.order_by(self.model.timestamp.desc(), self.model.id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(statement)
        return result.scalars().all()


record = CRUDRecord()
