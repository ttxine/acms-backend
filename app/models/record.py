"""Access and monitoring event record database model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.location_point import LocationPoint
    from app.models.person import Person


class Record(Base):
    """Record entity logging physical security passes and FaceID access events."""

    __tablename__ = "record"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("person.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    location_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("location_point.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    is_entry: Mapped[bool] = mapped_column(Boolean, nullable=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    access_granted: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # Relationships
    person: Mapped[Optional["Person"]] = relationship("Person", back_populates="records")
    location: Mapped["LocationPoint"] = relationship("LocationPoint", back_populates="records")

    __table_args__ = (
        Index("ix_record_person_timestamp", "person_id", "timestamp"),
        Index("ix_record_location_timestamp", "location_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return (
            f"<Record(id={self.id}, person_id={self.person_id}, location_id={self.location_id}, "
            f"is_entry={self.is_entry}, access_granted={self.access_granted})>"
        )
