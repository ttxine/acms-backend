"""Person (Employee) database model."""

from typing import TYPE_CHECKING, Optional
from sqlalchemy import BigInteger, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.face import Face
    from app.models.record import Record
    from app.models.session import Session


class Person(Base):
    """Person entity representing an employee or registered individual."""

    __tablename__ = "person"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Relationships
    faces: Mapped[list["Face"]] = relationship(
        "Face",
        back_populates="person",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    records: Mapped[list["Record"]] = relationship(
        "Record",
        back_populates="person",
        passive_deletes=True,
    )
    sessions: Mapped[list["Session"]] = relationship(
        "Session",
        back_populates="person",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Person(id={self.id}, full_name='{self.full_name}', is_active={self.is_active})>"
