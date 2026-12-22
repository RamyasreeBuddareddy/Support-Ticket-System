"""Pydantic schemas and enums for validating API requests and shaping responses."""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 2000


def _ensure_utc(value: datetime) -> datetime:
    """SQLite drops timezone info on read; re-attach UTC so JSON includes a timezone marker."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class TicketCategory(str, Enum):
    BILLING = "Billing"
    TECHNICAL = "Technical"
    ACCOUNT = "Account"
    DELIVERY = "Delivery"
    OTHER = "Other"


class TicketPriority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class TicketStatus(str, Enum):
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"


class TriageSource(str, Enum):
    AI = "ai"
    RULE_BASED = "rule-based"


# Strict forward-only workflow: Open -> In Progress -> Resolved.
ALLOWED_STATUS_TRANSITIONS: dict[TicketStatus, TicketStatus] = {
    TicketStatus.OPEN: TicketStatus.IN_PROGRESS,
    TicketStatus.IN_PROGRESS: TicketStatus.RESOLVED,
}


class TicketCreate(BaseModel):
    """Request body for POST /tickets."""

    title: str = Field(..., min_length=1, max_length=MAX_TITLE_LENGTH)
    description: str = Field(..., min_length=1, max_length=MAX_DESCRIPTION_LENGTH)

    @field_validator("title", "description")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        """Trim surrounding spaces and reject blank or whitespace-only text."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank or whitespace only.")
        return cleaned


class TicketUpdate(BaseModel):
    """Request body for PATCH /tickets/{id}. All fields are optional."""

    category: Optional[TicketCategory] = None
    priority: Optional[TicketPriority] = None
    status: Optional[TicketStatus] = None


class TicketHistoryResponse(BaseModel):
    """Single audit history entry shown on a ticket."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    field_name: str
    old_value: Optional[str] = None
    new_value: str
    changed_by: Optional[int] = None
    changed_by_email: Optional[str] = None
    changed_at: datetime

    @field_validator("changed_at")
    @classmethod
    def ensure_utc_timezone(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class TicketResponse(BaseModel):
    """Response shape returned for a single ticket."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int] = None
    owner_email: Optional[str] = None
    title: str
    description: str
    summary: str
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    triage_source: TriageSource
    created_at: datetime
    updated_at: datetime
    history: list[TicketHistoryResponse] = Field(default_factory=list)

    @field_validator("created_at", "updated_at")
    @classmethod
    def ensure_utc_timezone(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class PaginatedTicketsResponse(BaseModel):
    """Paginated response returned by GET /tickets."""

    items: list[TicketResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class TriageResult(BaseModel):
    """Internal result returned by the AI or rule-based triage service."""

    summary: str
    category: TicketCategory
    priority: TicketPriority
    triage_source: TriageSource

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        """Ensure the summary is non-empty and trimmed."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Summary must not be empty.")
        return cleaned


class StatsResponse(BaseModel):
    """Response shape returned by GET /stats for the dashboard."""

    total: int
    by_status: dict[str, int]
    by_category: dict[str, int]
    by_priority: dict[str, int]
