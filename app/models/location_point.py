"""Location point database model."""

from typing import TYPE_CHECKING
from sqlalchemy import Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import LocationType

if TYPE_CHECKING:
    from app.models.record import Record


class LocationPoint(Base):
    """LocationPoint entity representing access control points or workstations."""

    __tablename__ = "location_point"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    type: Mapped[LocationType] = mapped_column(
        Enum(LocationType, name="location_type", native_enum=True),
        nullable=False,
        index=True,
    )

    # Relationships
    records: Mapped[list["Record"]] = relationship(
        "Record",
        back_populates="location",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<LocationPoint(id={self.id}, name='{self.name}', type={self.type})>"
