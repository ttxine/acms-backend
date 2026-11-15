"""CRUD access layer package."""

from app.crud.base import CRUDBase
from app.crud.person import CRUDPerson, person

__all__ = [
    "CRUDBase",
    "CRUDPerson",
    "person",
]
