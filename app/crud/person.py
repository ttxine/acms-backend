"""CRUD operations for Person entity."""

from collections.abc import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.person import Person
from app.schemas.person import PersonCreate, PersonUpdate


class CRUDPerson(CRUDBase[Person, PersonCreate, PersonUpdate]):
    """Specialized CRUD operations for Person entities."""

    def __init__(self) -> None:
        """Initialize with Person model."""
        super().__init__(Person)

    async def get_multi_by_status(
        self,
        db: AsyncSession,
        *,
        is_active: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Person]:
        """Fetch people filtered by their active status with pagination."""
        statement = (
            select(self.model)
            .where(self.model.is_active == is_active)
            .offset(skip)
            .limit(limit)
            .order_by(self.model.id)
        )
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_by_department(
        self,
        db: AsyncSession,
        *,
        department: str,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Person]:
        """Fetch people belonging to a specific department."""
        statement = (
            select(self.model)
            .where(self.model.department == department)
            .offset(skip)
            .limit(limit)
            .order_by(self.model.id)
        )
        result = await db.execute(statement)
        return result.scalars().all()


person = CRUDPerson()
