"""REST API routes for managing support tickets, history, pagination, and stats."""

import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.models.ticket import Ticket
from app.models.ticket_history import TicketHistory
from app.models.user import User
from app.schemas.auth import UserRole
from app.schemas.ticket import (
    ALLOWED_STATUS_TRANSITIONS,
    PaginatedTicketsResponse,
    StatsResponse,
    TicketCategory,
    TicketCreate,
    TicketHistoryResponse,
    TicketPriority,
    TicketResponse,
    TicketStatus,
    TicketUpdate,
)
from app.services.auth import get_current_user, require_admin
from app.services.triage import triage_ticket

router = APIRouter(tags=["Tickets"])


def _get_ticket_or_404(ticket_id: int, db: Session) -> Ticket:
    """Fetch a ticket (with owner and history) by ID or raise a clear 404 error."""
    ticket = (
        db.query(Ticket)
        .options(joinedload(Ticket.owner), selectinload(Ticket.history))
        .filter(Ticket.id == ticket_id)
        .first()
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with id {ticket_id} was not found.",
        )
    return ticket


def _ensure_can_view_ticket(ticket: Ticket, current_user: User) -> None:
    """Admins can view any ticket; standard users can only view their own."""
    if current_user.role == UserRole.ADMIN.value:
        return
    if ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this ticket.",
        )


def _record_history(
    db: Session,
    ticket_id: int,
    field_name: str,
    old_value: Optional[str],
    new_value: str,
    user: User,
    changed_at: datetime,
) -> None:
    """Append an audit history record for a ticket."""
    db.add(
        TicketHistory(
            ticket_id=ticket_id,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            changed_by=user.id,
            changed_by_email=user.email,
            changed_at=changed_at,
        )
    )


@router.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ticket:
    """Create a new ticket owned by the logged-in user and triage it."""
    triage = triage_ticket(payload.title, payload.description)
    now = datetime.now(timezone.utc)

    ticket = Ticket(
        user_id=current_user.id,
        title=payload.title,
        description=payload.description,
        summary=triage.summary,
        category=triage.category.value,
        priority=triage.priority.value,
        status=TicketStatus.OPEN.value,
        triage_source=triage.triage_source.value,
        created_at=now,
        updated_at=now,
    )
    db.add(ticket)
    db.flush()  # Assigns ticket.id before creating the history record.

    _record_history(
        db=db,
        ticket_id=ticket.id,
        field_name="created",
        old_value=None,
        new_value=TicketStatus.OPEN.value,
        user=current_user,
        changed_at=now,
    )

    db.commit()
    return _get_ticket_or_404(ticket.id, db)


@router.get("/tickets", response_model=PaginatedTicketsResponse)
def list_tickets(
    status_filter: Optional[TicketStatus] = Query(default=None, alias="status"),
    priority: Optional[TicketPriority] = Query(default=None),
    category: Optional[TicketCategory] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedTicketsResponse:
    """List paginated tickets with filters and search.

    - Standard users only see their own tickets.
    - Admins see all tickets (including older tickets with `user_id = NULL`).
    """
    query = db.query(Ticket)

    if current_user.role != UserRole.ADMIN.value:
        query = query.filter(Ticket.user_id == current_user.id)

    if status_filter is not None:
        query = query.filter(Ticket.status == status_filter.value)
    if priority is not None:
        query = query.filter(Ticket.priority == priority.value)
    if category is not None:
        query = query.filter(Ticket.category == category.value)

    if search is not None and search.strip():
        # SQLAlchemy binds `pattern` as a parameter, preventing SQL injection.
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Ticket.title.ilike(pattern),
                Ticket.description.ilike(pattern),
                Ticket.summary.ilike(pattern),
            )
        )

    # Count total matching rows BEFORE applying LIMIT/OFFSET.
    total = query.count()
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    # selectinload/joinedload avoid N+1 queries when serializing owner and history.
    items = (
        query.options(joinedload(Ticket.owner), selectinload(Ticket.history))
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    return PaginatedTicketsResponse(
        items=[TicketResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ticket:
    """Fetch a single ticket (admin or owner only)."""
    ticket = _get_ticket_or_404(ticket_id, db)
    _ensure_can_view_ticket(ticket, current_user)
    return ticket


@router.get("/tickets/{ticket_id}/history", response_model=list[TicketHistoryResponse])
def get_ticket_history(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TicketHistory]:
    """Return the chronological history entries for a ticket (admin or owner only)."""
    ticket = _get_ticket_or_404(ticket_id, db)
    _ensure_can_view_ticket(ticket, current_user)
    return ticket.history


@router.patch("/tickets/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Ticket:
    """Admin-only: update a ticket's status, category, or priority and record history.

    - Status must follow: Open -> In Progress -> Resolved.
    - Original `triage_source` is intentionally preserved on manual corrections.
    """
    ticket = _get_ticket_or_404(ticket_id, db)
    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update: status, category, or priority.",
        )

    # Reject explicit JSON null values (e.g., {"status": null}).
    for field_name, field_value in updates.items():
        if field_value is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Field '{field_name}' cannot be null.",
            )

    now = datetime.now(timezone.utc)
    changed = False

    if "status" in updates:
        current_status = TicketStatus(ticket.status)
        new_status = updates["status"]

        if new_status != current_status:
            expected_next = ALLOWED_STATUS_TRANSITIONS.get(current_status)
            if new_status != expected_next:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Invalid status transition from '{current_status.value}' to "
                        f"'{new_status.value}'. Allowed flow: Open -> In Progress -> Resolved."
                    ),
                )
            _record_history(
                db, ticket.id, "status", current_status.value, new_status.value, admin_user, now
            )
            ticket.status = new_status.value
            changed = True

    if "category" in updates:
        new_category = updates["category"].value
        if new_category != ticket.category:
            _record_history(
                db, ticket.id, "category", ticket.category, new_category, admin_user, now
            )
            ticket.category = new_category
            changed = True

    if "priority" in updates:
        new_priority = updates["priority"].value
        if new_priority != ticket.priority:
            _record_history(
                db, ticket.id, "priority", ticket.priority, new_priority, admin_user, now
            )
            ticket.priority = new_priority
            changed = True

    if changed:
        ticket.updated_at = now
        db.commit()

    return _get_ticket_or_404(ticket.id, db)


@router.delete("/tickets/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket(
    ticket_id: int,
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    """Admin-only: delete a ticket and cascade-delete its history."""
    ticket = _get_ticket_or_404(ticket_id, db)
    db.delete(ticket)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/stats", response_model=StatsResponse)
def get_stats(
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StatsResponse:
    """Admin-only: return ticket counts grouped by status, category, and priority."""
    total = db.query(func.count(Ticket.id)).scalar() or 0

    by_status = {item.value: 0 for item in TicketStatus}
    by_category = {item.value: 0 for item in TicketCategory}
    by_priority = {item.value: 0 for item in TicketPriority}

    for value, count in db.query(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status).all():
        by_status[value] = count

    for value, count in db.query(Ticket.category, func.count(Ticket.id)).group_by(Ticket.category).all():
        by_category[value] = count

    for value, count in db.query(Ticket.priority, func.count(Ticket.id)).group_by(Ticket.priority).all():
        by_priority[value] = count

    return StatsResponse(
        total=total,
        by_status=by_status,
        by_category=by_category,
        by_priority=by_priority,
    )
