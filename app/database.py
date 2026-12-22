"""SQLAlchemy database engine, session factory, safe migrations, and FastAPI dependency."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL

# SQLite normally allows a connection to be used only on the thread that created it.
# FastAPI can run sync endpoints across worker threads, so we disable that check for SQLite.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)


def enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Turn on SQLite foreign key enforcement so ON DELETE CASCADE actually runs."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


if DATABASE_URL.startswith("sqlite"):
    event.listen(engine, "connect", enable_sqlite_foreign_keys)

# Each request gets its own database session from this factory.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class that all SQLAlchemy ORM models inherit from."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a DB session and always closes it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_database(target_engine: Engine) -> None:
    """Create missing tables and safely upgrade older SQLite databases without losing tickets.

    - Adds nullable `tickets.user_id` if missing (older tickets keep `user_id = NULL`,
      so admins can still view/manage them and no fake owner is invented).
    - Adds an initial `created` row in `ticket_history` for any older ticket that
      does not have history entries yet (idempotent across restarts).
    """
    Base.metadata.create_all(bind=target_engine)

    inspector = inspect(target_engine)
    if "tickets" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("tickets")}
    with target_engine.begin() as conn:
        if "user_id" not in existing_cols:
            conn.execute(
                text(
                    "ALTER TABLE tickets "
                    "ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE SET NULL"
                )
            )
            conn.execute(
                text("CREATE INDEX IF NOT EXISTS ix_tickets_user_id ON tickets (user_id)")
            )

        # Backfill a single initial history row for older tickets created before history existed.
        if "ticket_history" in inspector.get_table_names():
            conn.execute(
                text(
                    """
                    INSERT INTO ticket_history (
                        ticket_id, field_name, old_value, new_value,
                        changed_by, changed_by_email, changed_at
                    )
                    SELECT
                        t.id, 'created', NULL, t.status,
                        NULL, 'legacy (before history)', t.created_at
                    FROM tickets t
                    WHERE NOT EXISTS (
                        SELECT 1 FROM ticket_history h WHERE h.ticket_id = t.id
                    )
                    """
                )
            )
