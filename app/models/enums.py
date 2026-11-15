"""Enumerations used across database models and schemas."""

import enum


class LocationType(str, enum.Enum):
    """Types of access control and monitoring locations."""

    ENTRY = "ENTRY"
    WORKSTATION = "WORKSTATION"


class SessionType(str, enum.Enum):
    """Types of tracked sessions."""

    WORK = "WORK"
    REST = "REST"
