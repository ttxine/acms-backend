"""CRUD operations for Person entity."""

from collections.abc import Sequence
from typing import Optional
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

    async def get_multi_filtered(
        self,
        db: AsyncSession,
        *,
        is_active: Optional[bool] = None,
        department: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Person]:
        """Fetch people with optional combined active status and department filters."""
        statement = select(self.model)
        if is_active is not None:
            statement = statement.where(self.model.is_active == is_active)
        if department is not None:
            statement = statement.where(self.model.department == department)

        statement = statement.order_by(self.model.id).offset(skip).limit(limit)
        result = await db.execute(statement)
        return result.scalars().all()

    async def get_by_ids(
        self,
        db: AsyncSession,
        *,
        person_ids: Sequence[int],
    ) -> Sequence[Person]:
        """Fetch multiple employees by their IDs in a single query."""
        if not person_ids:
            return []
        statement = select(self.model).where(self.model.id.in_(person_ids))
        result = await db.execute(statement)
        return result.scalars().all()


person = CRUDPerson()
