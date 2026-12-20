"""FastAPI dependency injection helpers."""

from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.services.attendance import AttendanceService, attendance_service

# Alias directly so overriding get_async_session also overrides get_db
get_db = get_async_session


def get_attendance_service() -> AttendanceService:
    """Return the shared AttendanceService instance."""
    return attendance_service


DbSession = Annotated[AsyncSession, Depends(get_db)]
AttendanceSvc = Annotated[AttendanceService, Depends(get_attendance_service)]
