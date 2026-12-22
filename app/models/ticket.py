"""SQLAlchemy ORM model for support tickets."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.ticket_history import TicketHistory
    from app.models.user import User


def utc_now() -> datetime:
    """Return the current UTC timestamp (timezone-aware)."""
    return datetime.now(timezone.utc)


class Ticket(Base):
    """Represents a single row in the `tickets` table."""

    __tablename__ = "tickets"

    # Database-level CHECK constraints act as a second safety net behind Pydantic validation.
    __table_args__ = (
        CheckConstraint(
            "category IN ('Billing', 'Technical', 'Account', 'Delivery', 'Other')",
            name="ck_tickets_category",
        ),
        CheckConstraint(
            "priority IN ('Low', 'Medium', 'High', 'Critical')",
            name="ck_tickets_priority",
        ),
        CheckConstraint(
            "recommended_priority IN ('Low', 'Medium', 'High', 'Critical')",
            name="ck_tickets_recommended_priority",
        ),
        CheckConstraint(
            "sentiment IN ('Positive', 'Neutral', 'Negative')",
            name="ck_tickets_sentiment",
        ),
        CheckConstraint(
            "customer_emotion IN ('Happy', 'Satisfied', 'Neutral', 'Frustrated', 'Angry', 'Worried')",
            name="ck_tickets_customer_emotion",
        ),
        CheckConstraint(
            "sentiment_score IS NULL OR (sentiment_score >= -1.0 AND sentiment_score <= 1.0)",
            name="ck_tickets_sentiment_score",
        ),
        CheckConstraint(
            "status IN ('Open', 'In Progress', 'Resolved')",
            name="ck_tickets_status",
        ),
        CheckConstraint(
            "triage_source IN ('ai', 'rule-based')",
            name="ck_tickets_triage_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    # Nullable so older tickets created before login was added are preserved (visible to admins).
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    # Indexed because users filter tickets and build dashboard stats on these columns.
    category: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    recommended_priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Medium",
    )
    sentiment: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Neutral",
        index=True,
    )
    customer_emotion: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Neutral",
    )
    # Optional score from -1.0 (very negative) to +1.0 (very positive).
    sentiment_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Open",
        index=True,
    )

    # Records whether the ticket was originally triaged by AI or keyword fallback.
    # Kept unchanged when an admin manually corrects category or priority.
    triage_source: Mapped[str] = mapped_column(String(20), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    owner: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])
    history: Mapped[list["TicketHistory"]] = relationship(
        "TicketHistory",
        order_by="TicketHistory.changed_at.asc(), TicketHistory.id.asc()",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def owner_email(self) -> Optional[str]:
        """Convenience property serialized by Pydantic for displaying the ticket creator."""
        return self.owner.email if self.owner is not None else None
