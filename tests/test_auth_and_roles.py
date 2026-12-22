"""Tests for authentication, JWT expiry/logout, RBAC authorization, and DB migration."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app import config
from app.database import migrate_database
from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.ticket import TicketCategory, TicketPriority, TriageResult, TriageSource


def _mock_triage() -> TriageResult:
    return TriageResult(
        summary="Issue summary line 1.\nIssue summary line 2.",
        category=TicketCategory.ACCOUNT,
        priority=TicketPriority.MEDIUM,
        triage_source=TriageSource.AI,
    )


def test_register_login_me_and_logout_flow(client: TestClient) -> None:
    # Self-registration always assigns role="user", even if client sends role="admin".
    reg = client.post(
        "/auth/register",
        json={"email": "  NewUser@Example.com ", "password": "Password123!", "role": "admin"},
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["user"]["email"] == "newuser@example.com"
    assert reg_data["user"]["role"] == "user"

    # Duplicate email returns 409 Conflict.
    dup = client.post(
        "/auth/register",
        json={"email": "newuser@example.com", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Weak/blank password or invalid email returns 422.
    assert client.post("/auth/register", json={"email": "bad-email", "password": "Password123!"}).status_code == 422
    assert client.post("/auth/register", json={"email": "ok@example.com", "password": "short"}).status_code == 422
    assert client.post("/auth/register", json={"email": "ok@example.com", "password": "        "}).status_code == 422

    # Wrong password returns 401 with generic error.
    bad_login = client.post(
        "/auth/login",
        json={"email": "newuser@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login returns a fresh JWT.
    login = client.post(
        "/auth/login",
        json={"email": "newuser@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get("/auth/me", headers=headers).status_code == 200

    # Logout increments token_version and immediately invalidates the JWT.
    assert client.post("/auth/logout", headers=headers).status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.get("/tickets", headers=headers).status_code == 401


def test_expired_and_invalid_jwt_rejected(client: TestClient, regular_user: User) -> None:
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired_token = jwt.encode(
        {
            "sub": str(regular_user.id),
            "role": regular_user.role,
            "tv": regular_user.token_version,
            "iat": int((past - timedelta(minutes=10)).timestamp()),
            "exp": int(past.timestamp()),
        },
        config.JWT_SECRET_KEY,
        algorithm=config.JWT_ALGORITHM,
    )
    expired_headers = {"Authorization": f"Bearer {expired_token}"}
    assert client.get("/tickets", headers=expired_headers).status_code == 401

    bad_headers = {"Authorization": "Bearer not-a-valid-jwt"}
    assert client.get("/tickets", headers=bad_headers).status_code == 401


def test_unauthenticated_requests_return_401(client: TestClient) -> None:
    assert client.get("/tickets").status_code == 401
    assert client.post("/tickets", json={"title": "A", "description": "B"}).status_code == 401
    assert client.get("/tickets/1").status_code == 401
    assert client.get("/tickets/1/history").status_code == 401
    assert client.patch("/tickets/1", json={"status": "In Progress"}).status_code == 401
    assert client.delete("/tickets/1").status_code == 401
    assert client.get("/stats").status_code == 401
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/logout").status_code == 401


def test_role_based_access_control(
    client: TestClient,
    user_headers: dict[str, str],
    other_user_headers: dict[str, str],
    admin_headers: dict[str, str],
    db_session: Session,
) -> None:
    # Insert a legacy pre-auth ticket with user_id=None.
    legacy = Ticket(
        user_id=None,
        title="Legacy issue",
        description="Created before auth existed",
        summary="Legacy issue\nCreated before auth.",
        category="Other",
        priority="Medium",
        status="Open",
        triage_source="rule-based",
    )
    db_session.add(legacy)
    db_session.commit()
    db_session.refresh(legacy)

    with patch("app.routes.tickets.triage_ticket", return_value=_mock_triage()):
        alice_ticket = client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "Alice ticket", "description": "Alice account issue"},
        ).json()
        bob_ticket = client.post(
            "/tickets",
            headers=other_user_headers,
            json={"title": "Bob ticket", "description": "Bob account issue"},
        ).json()

    # Alice sees ONLY her own ticket (not Bob's, not legacy).
    alice_list = client.get("/tickets", headers=user_headers).json()
    assert alice_list["total"] == 1
    assert [t["id"] for t in alice_list["items"]] == [alice_ticket["id"]]

    # Alice cannot read Bob's ticket or legacy ticket or their history (403).
    assert client.get(f"/tickets/{bob_ticket['id']}", headers=user_headers).status_code == 403
    assert client.get(f"/tickets/{bob_ticket['id']}/history", headers=user_headers).status_code == 403
    assert client.get(f"/tickets/{legacy.id}", headers=user_headers).status_code == 403

    # Regular users cannot PATCH, DELETE, or view /stats (even for their own ticket).
    assert (
        client.patch(f"/tickets/{alice_ticket['id']}", headers=user_headers, json={"status": "In Progress"}).status_code
        == 403
    )
    assert client.delete(f"/tickets/{alice_ticket['id']}", headers=user_headers).status_code == 403
    assert client.get("/stats", headers=user_headers).status_code == 403

    # Admin sees ALL 3 tickets (Alice + Bob + Legacy), global stats, and can update/delete.
    admin_list = client.get("/tickets", headers=admin_headers).json()
    assert admin_list["total"] == 3
    assert client.get("/stats", headers=admin_headers).json()["total"] == 3
    assert client.get(f"/tickets/{legacy.id}", headers=admin_headers).status_code == 200
    assert (
        client.patch(f"/tickets/{legacy.id}", headers=admin_headers, json={"status": "In Progress"}).status_code
        == 200
    )
    assert client.delete(f"/tickets/{bob_ticket['id']}", headers=admin_headers).status_code == 204


def test_migrate_database_preserves_older_tickets_idempotently(tmp_path: Path) -> None:
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        """
        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title VARCHAR(200) NOT NULL,
            description TEXT NOT NULL,
            summary TEXT NOT NULL,
            category VARCHAR(20) NOT NULL,
            priority VARCHAR(10) NOT NULL,
            status VARCHAR(20) NOT NULL,
            triage_source VARCHAR(20) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO tickets (
            title, description, summary, category, priority, status,
            triage_source, created_at, updated_at
        ) VALUES (
            'Old ticket', 'Before migration', 'Old ticket\nBefore migration',
            'Billing', 'High', 'Open', 'rule-based',
            '2026-12-01 10:00:00', '2026-12-01 10:00:00'
        )
        """
    )
    conn.commit()
    conn.close()

    legacy_engine = create_engine(f"sqlite:///{db_file}")
    try:
        # Run twice to confirm migration is safe and idempotent.
        migrate_database(legacy_engine)
        migrate_database(legacy_engine)

        with legacy_engine.connect() as check:
            rows = check.execute(text("SELECT id, user_id, title FROM tickets")).fetchall()
            assert len(rows) == 1
            assert rows[0][1] is None
            assert rows[0][2] == "Old ticket"

            history_rows = check.execute(
                text("SELECT ticket_id, field_name, old_value, new_value FROM ticket_history")
            ).fetchall()
            assert len(history_rows) == 1
            assert tuple(history_rows[0]) == (1, "created", None, "Open")
    finally:
        legacy_engine.dispose()
