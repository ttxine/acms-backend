"""CRUD operations for LocationPoint entity."""

from collections.abc import Sequence
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.enums import LocationType
from app.models.location_point import LocationPoint
from app.schemas.location_point import LocationPointCreate, LocationPointUpdate


class CRUDLocationPoint(CRUDBase[LocationPoint, LocationPointCreate, LocationPointUpdate]):
    """Specialized CRUD operations for LocationPoint entities."""

    def __init__(self) -> None:
        """Initialize with LocationPoint model."""
        super().__init__(LocationPoint)

    async def get_by_type(
        self,
        db: AsyncSession,
        *,
        location_type: LocationType,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[LocationPoint]:
        """Fetch location points filtered by location type with pagination."""
        statement = (
            select(self.model)
            .where(self.model.type == location_type)
            .offset(skip)
            .limit(limit)
            .order_by(self.model.id)
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_by_name(
        self,
        db: AsyncSession,
        *,
        name: str,
    ) -> Optional[LocationPoint]:
        """Fetch a single location point by its unique name."""
        statement = select(self.model).where(self.model.name == name)
        result = await db.execute(statement)
        return result.scalar_one_or_none()


location_point = CRUDLocationPoint()
