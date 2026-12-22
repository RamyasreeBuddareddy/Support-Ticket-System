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


def _rebuild_tickets_table_for_sentiment_and_critical(target_engine: Engine, existing_cols: set[str]) -> None:
    """Safely rebuild SQLite `tickets` table so new columns and CHECK constraints apply.

    SQLite does not support ALTER TABLE ... DROP CONSTRAINT, so upgrading an older
    table whose CHECK constraint only allows ('Low','Medium','High') requires copying
    rows into a new table with foreign keys temporarily disabled so ticket_history
    rows are never cascade-deleted during the swap.
    """
    user_id_expr = "user_id" if "user_id" in existing_cols else "NULL"
    sentiment_expr = "COALESCE(sentiment, 'Neutral')" if "sentiment" in existing_cols else "'Neutral'"
    emotion_expr = (
        "COALESCE(customer_emotion, 'Neutral')" if "customer_emotion" in existing_cols else "'Neutral'"
    )
    score_expr = "sentiment_score" if "sentiment_score" in existing_cols else "NULL"
    rec_priority_expr = (
        "COALESCE(recommended_priority, priority)" if "recommended_priority" in existing_cols else "priority"
    )

    raw_conn = target_engine.raw_connection()
    try:
        cursor = raw_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=OFF")
        cursor.execute("BEGIN")
        try:
            cursor.execute("DROP TABLE IF EXISTS tickets_new")
            cursor.execute(
                """
                CREATE TABLE tickets_new (
                    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    title VARCHAR(200) NOT NULL,
                    description TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    category VARCHAR(20) NOT NULL,
                    priority VARCHAR(20) NOT NULL,
                    recommended_priority VARCHAR(20) NOT NULL DEFAULT 'Medium',
                    sentiment VARCHAR(20) NOT NULL DEFAULT 'Neutral',
                    customer_emotion VARCHAR(30) NOT NULL DEFAULT 'Neutral',
                    sentiment_score FLOAT,
                    status VARCHAR(20) NOT NULL DEFAULT 'Open',
                    triage_source VARCHAR(20) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    CONSTRAINT ck_tickets_category CHECK (
                        category IN ('Billing', 'Technical', 'Account', 'Delivery', 'Other')
                    ),
                    CONSTRAINT ck_tickets_priority CHECK (
                        priority IN ('Low', 'Medium', 'High', 'Critical')
                    ),
                    CONSTRAINT ck_tickets_recommended_priority CHECK (
                        recommended_priority IN ('Low', 'Medium', 'High', 'Critical')
                    ),
                    CONSTRAINT ck_tickets_sentiment CHECK (
                        sentiment IN ('Positive', 'Neutral', 'Negative')
                    ),
                    CONSTRAINT ck_tickets_customer_emotion CHECK (
                        customer_emotion IN ('Happy', 'Satisfied', 'Neutral', 'Frustrated', 'Angry', 'Worried')
                    ),
                    CONSTRAINT ck_tickets_sentiment_score CHECK (
                        sentiment_score IS NULL OR (sentiment_score >= -1.0 AND sentiment_score <= 1.0)
                    ),
                    CONSTRAINT ck_tickets_status CHECK (
                        status IN ('Open', 'In Progress', 'Resolved')
                    ),
                    CONSTRAINT ck_tickets_triage_source CHECK (
                        triage_source IN ('ai', 'rule-based')
                    )
                )
                """
            )
            cursor.execute(
                f"""
                INSERT INTO tickets_new (
                    id, user_id, title, description, summary,
                    category, priority, recommended_priority,
                    sentiment, customer_emotion, sentiment_score,
                    status, triage_source, created_at, updated_at
                )
                SELECT
                    id, {user_id_expr}, title, description, summary,
                    category, priority, {rec_priority_expr},
                    {sentiment_expr}, {emotion_expr}, {score_expr},
                    status, triage_source, created_at, updated_at
                FROM tickets
                """
            )
            cursor.execute("DROP TABLE tickets")
            cursor.execute("ALTER TABLE tickets_new RENAME TO tickets")

            for index_sql in (
                "CREATE INDEX IF NOT EXISTS ix_tickets_id ON tickets (id)",
                "CREATE INDEX IF NOT EXISTS ix_tickets_user_id ON tickets (user_id)",
                "CREATE INDEX IF NOT EXISTS ix_tickets_category ON tickets (category)",
                "CREATE INDEX IF NOT EXISTS ix_tickets_priority ON tickets (priority)",
                "CREATE INDEX IF NOT EXISTS ix_tickets_sentiment ON tickets (sentiment)",
                "CREATE INDEX IF NOT EXISTS ix_tickets_status ON tickets (status)",
            ):
                cursor.execute(index_sql)

            raw_conn.commit()
        except Exception:
            raw_conn.rollback()
            raise
        finally:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    finally:
        raw_conn.close()


def migrate_database(target_engine: Engine) -> None:
    """Create missing tables and safely upgrade older SQLite databases without losing tickets.

    - Adds nullable `tickets.user_id` if missing (older tickets keep `user_id = NULL`,
      so admins can still view/manage them and no fake owner is invented).
    - Adds sentiment columns (`sentiment`, `customer_emotion`, `sentiment_score`,
      `recommended_priority`) and upgrades CHECK constraints to include `Critical`.
    - Adds an initial `created` row in `ticket_history` for any older ticket that
      does not have history entries yet (idempotent across restarts).
    """
    Base.metadata.create_all(bind=target_engine)

    inspector = inspect(target_engine)
    if "tickets" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("tickets")}

    with target_engine.connect() as conn:
        ddl_row = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='table' AND name='tickets'")
        ).fetchone()
    table_ddl = ddl_row[0] if ddl_row and ddl_row[0] else ""

    required_cols = {
        "user_id",
        "recommended_priority",
        "sentiment",
        "customer_emotion",
        "sentiment_score",
    }
    needs_rebuild = (
        not required_cols.issubset(existing_cols)
        or "'Critical'" not in table_ddl
        or "ck_tickets_sentiment" not in table_ddl
    )

    if needs_rebuild and target_engine.dialect.name == "sqlite":
        _rebuild_tickets_table_for_sentiment_and_critical(target_engine, existing_cols)

    # Backfill a single initial history row for older tickets created before history existed.
    inspector = inspect(target_engine)
    if "ticket_history" in inspector.get_table_names():
        with target_engine.begin() as conn:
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
