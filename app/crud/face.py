"""CRUD operations for Face biometric entity and vector search."""

from collections.abc import Sequence
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.face import Face
from app.schemas.face import FaceCreate, FaceUpdate


class CRUDFace(CRUDBase[Face, FaceCreate, FaceUpdate]):
    """CRUD operations for biometric Face records with pgvector similarity search."""

    def __init__(self) -> None:
        """Initialize CRUDFace with Face model."""
        super().__init__(Face)

    async def get_by_person_id(
        self,
        db: AsyncSession,
        *,
        person_id: int,
    ) -> Sequence[Face]:
        """
        Fetch all biometric face records associated with a specific person.

        Args:
            db: Active AsyncSession.
            person_id: ID of the person.

        Returns:
            Sequence of Face instances.
        """
        statement = select(self.model).where(self.model.person_id == person_id)
        result = await db.execute(statement)
        return result.scalars().all()

    async def search_by_embedding(
        self,
        db: AsyncSession,
        *,
        embedding: list[float],
        limit: int = 1,
        threshold: Optional[float] = None,
    ) -> Sequence[tuple[Face, float]]:
        """
        Perform approximate nearest neighbor search using pgvector cosine distance.

        Args:
            db: Active AsyncSession.
            embedding: 512-dimensional query vector.
            limit: Maximum number of closest matches to return.
            threshold: Maximum allowed cosine distance cutoff. Results with distance > threshold are excluded.

        Returns:
            Sequence of tuples (Face, cosine_distance) sorted by ascending distance.
        """
        distance_expr = self.model.embedding.cosine_distance(embedding)
        statement = select(self.model, distance_expr.label("distance"))

        if threshold is not None:
            statement = statement.where(distance_expr <= threshold)

        statement = statement.order_by(distance_expr).limit(limit)

        result = await db.execute(statement)
        return [(row[0], float(row[1])) for row in result.all()]


face = CRUDFace()
