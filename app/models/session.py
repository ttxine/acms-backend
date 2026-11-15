"""Work and rest session database model."""

from datetime import date, datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import BigInteger, Date, DateTime, Enum, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import SessionType

if TYPE_CHECKING:
    from app.models.person import Person


class Session(Base):
    """Session entity tracking work activity and rest intervals for an employee."""

    __tablename__ = "session"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("person.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    type: Mapped[SessionType] = mapped_column(
        Enum(SessionType, name="session_type", native_enum=True),
        nullable=False,
    )
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    person: Mapped["Person"] = relationship("Person", back_populates="sessions")

    __table_args__ = (
        Index("ix_session_person_date", "person_id", "work_date"),
        Index(
            "ix_session_active_person",
            "person_id",
            postgresql_where=(text("end_time IS NULL")),
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Session(id={self.id}, person_id={self.person_id}, work_date={self.work_date}, "
            f"type={self.type}, start_time={self.start_time}, end_time={self.end_time})>"
        )
