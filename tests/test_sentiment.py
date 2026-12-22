"""Tests for AI-powered sentiment analysis, emotions, Critical priority, fallback, and migration."""

import json
from pathlib import Path
import sqlite3
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.database import migrate_database
from app.schemas.ticket import (
    CustomerEmotion,
    TicketCategory,
    TicketPriority,
    TicketSentiment,
    TriageResult,
    TriageSource,
)
from app.services.fallback_triage import triage_with_rules
from app.services.triage import triage_ticket


def _make_fake_completion(content: str | None) -> MagicMock:
    completion = MagicMock()
    completion.choices[0].message.content = content
    return completion


def test_ai_positive_sentiment_detection() -> None:
    payload = json.dumps(
        {
            "summary": "Customer praised the fast delivery.\nNo action required.",
            "category": "Delivery",
            "priority": "Low",
            "sentiment": "Positive",
            "customer_emotion": "Happy",
            "sentiment_score": 0.92,
        }
    )
    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(payload)
        res = triage_ticket("Thank you!", "Your support team was amazing and super fast.")

    assert res.triage_source == TriageSource.AI
    assert res.sentiment == TicketSentiment.POSITIVE
    assert res.customer_emotion == CustomerEmotion.HAPPY
    assert res.sentiment_score == 0.92
    assert res.priority == TicketPriority.LOW


def test_ai_negative_and_frustrated_detection() -> None:
    payload = json.dumps(
        {
            "summary": "App keeps crashing on checkout.\nCustomer is frustrated after repeated attempts.",
            "category": "Technical",
            "priority": "High",
            "sentiment": "Negative",
            "customer_emotion": "Frustrated",
            "sentiment_score": -0.78,
        }
    )
    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(payload)
        res = triage_ticket("Still crashing!", "I am so frustrated, the app keeps crashing every time.")

    assert res.sentiment == TicketSentiment.NEGATIVE
    assert res.customer_emotion == CustomerEmotion.FRUSTRATED
    assert res.sentiment_score == -0.78
    assert res.priority == TicketPriority.HIGH


def test_ai_neutral_sentiment_with_critical_security_priority() -> None:
    payload = json.dumps(
        {
            "summary": "Customer reports unauthorized account access.\nImmediate security review needed.",
            "category": "Account",
            "priority": "Critical",
            "sentiment": "Neutral",
            "customer_emotion": "Neutral",
            "sentiment_score": 0.0,
        }
    )
    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(payload)
        res = triage_ticket(
            "Account hacked",
            "My account was hacked yesterday. Please review the access logs.",
        )

    assert res.sentiment == TicketSentiment.NEUTRAL
    assert res.customer_emotion == CustomerEmotion.NEUTRAL
    assert res.priority == TicketPriority.CRITICAL
    assert res.category == TicketCategory.ACCOUNT


def test_groq_api_failure_and_timeout_use_sentiment_fallback() -> None:
    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.side_effect = RuntimeError("Service unavailable")
        fail_res = triage_ticket("Terrible service", "This is unacceptable, I am furious about my bill.")
    assert fail_res.triage_source == TriageSource.RULE_BASED
    assert fail_res.sentiment == TicketSentiment.NEGATIVE
    assert fail_res.customer_emotion == CustomerEmotion.ANGRY

    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.side_effect = TimeoutError("Timed out")
        timeout_res = triage_ticket("Very frustrated", "The checkout page is still broken and keeps crashing.")
    assert timeout_res.triage_source == TriageSource.RULE_BASED
    assert timeout_res.sentiment == TicketSentiment.NEGATIVE
    assert timeout_res.customer_emotion == CustomerEmotion.FRUSTRATED


def test_invalid_ai_sentiment_or_score_falls_back() -> None:
    bad_payloads = [
        json.dumps(
            {
                "summary": "A\nB",
                "category": "Billing",
                "priority": "High",
                "sentiment": "Furious",  # Invalid enum
                "customer_emotion": "Angry",
            }
        ),
        json.dumps(
            {
                "summary": "A\nB",
                "category": "Billing",
                "priority": "High",
                "sentiment": "Negative",
                "customer_emotion": "Frustrated",
                "sentiment_score": 2.5,  # Out of [-1.0, 1.0]
            }
        ),
    ]
    for bad in bad_payloads:
        with (
            patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
            patch("app.services.ai_triage.Groq") as mock_groq,
        ):
            mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(bad)
            res = triage_ticket("Refund invoice", "Double charged on my card.")
        assert res.triage_source == TriageSource.RULE_BASED


def test_rule_based_fallback_sentiment_and_critical_priority() -> None:
    pos = triage_with_rules("Great support!", "Thank you, everything works great and I am happy.")
    assert pos.sentiment == TicketSentiment.POSITIVE
    assert pos.customer_emotion == CustomerEmotion.HAPPY
    assert pos.sentiment_score is not None and pos.sentiment_score > 0

    neu = triage_with_rules("Account settings", "Please share the steps to change my email address.")
    assert neu.sentiment == TicketSentiment.NEUTRAL
    assert neu.customer_emotion == CustomerEmotion.NEUTRAL
    assert neu.sentiment_score == 0.0

    neg = triage_with_rules("Very frustrated", "This app keeps crashing and I am annoyed.")
    assert neg.sentiment == TicketSentiment.NEGATIVE
    assert neg.customer_emotion == CustomerEmotion.FRUSTRATED
    assert neg.sentiment_score is not None and neg.sentiment_score < 0

    # Neutral wording + security incident MUST still get Critical priority.
    hack = triage_with_rules(
        "Account hacked",
        "My account was hacked yesterday. Please review the access logs.",
    )
    assert hack.priority == TicketPriority.CRITICAL
    assert hack.category == TicketCategory.ACCOUNT
    assert hack.sentiment == TicketSentiment.NEUTRAL
    assert hack.customer_emotion == CustomerEmotion.NEUTRAL


def test_rule_based_neutral_technical_and_billing_reports() -> None:
    invoice = triage_with_rules(
        "Invoice download issue",
        "I am unable to download my monthly invoice. Please check this issue.",
    )
    assert invoice.category == TicketCategory.BILLING
    assert invoice.priority == TicketPriority.MEDIUM
    assert invoice.sentiment == TicketSentiment.NEUTRAL
    assert invoice.customer_emotion == CustomerEmotion.NEUTRAL
    assert invoice.sentiment_score == 0.0

    not_working = triage_with_rules(
        "Export button not working",
        "The export button is not working on the dashboard. Please investigate.",
    )
    assert not_working.category == TicketCategory.TECHNICAL
    assert not_working.priority == TicketPriority.MEDIUM
    assert not_working.sentiment == TicketSentiment.NEUTRAL
    assert not_working.customer_emotion == CustomerEmotion.NEUTRAL

    # Urgency/billing severity must NOT force Negative sentiment when tone is factual.
    double_charge = triage_with_rules(
        "Double charged",
        "My card was charged twice for the last invoice. Please refund one charge.",
    )
    assert double_charge.category == TicketCategory.BILLING
    assert double_charge.priority == TicketPriority.HIGH
    assert double_charge.sentiment == TicketSentiment.NEUTRAL
    assert double_charge.customer_emotion == CustomerEmotion.NEUTRAL


def test_rule_based_frustrated_and_positive_feedback() -> None:
    frustrated = triage_with_rules(
        "Repeated issue",
        "I am extremely frustrated. I have reported this issue several times and nobody has fixed it.",
    )
    assert frustrated.sentiment == TicketSentiment.NEGATIVE
    assert frustrated.customer_emotion == CustomerEmotion.FRUSTRATED
    assert frustrated.sentiment_score is not None and frustrated.sentiment_score < 0

    satisfied = triage_with_rules(
        "Great service",
        "Thank you for resolving this quickly, I really appreciate the helpful support.",
    )
    assert satisfied.sentiment == TicketSentiment.POSITIVE
    assert satisfied.customer_emotion == CustomerEmotion.SATISFIED
    assert satisfied.sentiment_score is not None and satisfied.sentiment_score > 0


def test_ai_prompt_distinguishes_neutral_reporting_from_frustration() -> None:
    from app.services.ai_triage import SYSTEM_PROMPT

    assert "factual problem reporting" in SYSTEM_PROMPT.lower()
    assert "do not confuse ticket urgency with customer sentiment" in SYSTEM_PROMPT.lower()
    assert "unable to download my monthly invoice" in SYSTEM_PROMPT.lower()
    assert "extremely frustrated" in SYSTEM_PROMPT.lower()
    assert "critical" in SYSTEM_PROMPT.lower()


def test_frontend_date_formatter_specifies_12h_time_and_handles_invalid_inputs() -> None:
    from pathlib import Path

    js = Path("app/static/app.js").read_text(encoding="utf-8")
    assert 'hour: "numeric"' in js
    assert 'minute: "2-digit"' in js
    assert 'second: "2-digit"' in js
    assert "hour12: true" in js
    assert 'if (!isoString) return "—"' in js


def test_sentiment_api_response_filter_override_and_analytics(
    client: TestClient,
    user_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    with patch("app.routes.tickets.triage_ticket") as mock_triage:
        mock_triage.side_effect = [
            TriageResult(
                summary="User praised onboarding.\nEverything works smoothly.",
                category=TicketCategory.OTHER,
                priority=TicketPriority.LOW,
                sentiment=TicketSentiment.POSITIVE,
                customer_emotion=CustomerEmotion.SATISFIED,
                sentiment_score=0.7,
                triage_source=TriageSource.AI,
            ),
            TriageResult(
                summary="Account hacked reported calmly.\nUrgent investigation needed.",
                category=TicketCategory.ACCOUNT,
                priority=TicketPriority.CRITICAL,
                sentiment=TicketSentiment.NEUTRAL,
                customer_emotion=CustomerEmotion.NEUTRAL,
                sentiment_score=0.0,
                triage_source=TriageSource.AI,
            ),
            TriageResult(
                summary="Repeated crashes frustrating user.\nCheckout blocked.",
                category=TicketCategory.TECHNICAL,
                priority=TicketPriority.HIGH,
                sentiment=TicketSentiment.NEGATIVE,
                customer_emotion=CustomerEmotion.FRUSTRATED,
                sentiment_score=-0.8,
                triage_source=TriageSource.AI,
            ),
            TriageResult(
                summary="Double charge upset customer.\nRefund requested.",
                category=TicketCategory.BILLING,
                priority=TicketPriority.HIGH,
                sentiment=TicketSentiment.NEGATIVE,
                customer_emotion=CustomerEmotion.FRUSTRATED,
                sentiment_score=-0.75,
                triage_source=TriageSource.AI,
            ),
        ]
        client.post("/tickets", headers=user_headers, json={"title": "Nice app", "description": "Works smoothly."})
        crit = client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "Account hacked", "description": "Unauthorized access noticed."},
        ).json()
        client.post("/tickets", headers=user_headers, json={"title": "Crash", "description": "So frustrated."})
        client.post("/tickets", headers=user_headers, json={"title": "Charged twice", "description": "Very frustrated."})

    # Ticket response includes sentiment, emotion, score, and recommended_priority.
    assert crit["priority"] == "Critical"
    assert crit["recommended_priority"] == "Critical"
    assert crit["sentiment"] == "Neutral"
    assert crit["customer_emotion"] == "Neutral"
    assert crit["sentiment_score"] == 0.0

    # Admin overriding priority preserves recommended_priority.
    upd = client.patch(f"/tickets/{crit['id']}", headers=admin_headers, json={"priority": "High"}).json()
    assert upd["priority"] == "High"
    assert upd["recommended_priority"] == "Critical"

    # Sentiment filter works cleanly.
    neg_resp = client.get("/tickets?sentiment=Negative", headers=admin_headers).json()
    assert neg_resp["total"] == 2
    assert all(t["sentiment"] == "Negative" for t in neg_resp["items"])

    # Regular users still cannot access admin analytics.
    assert client.get("/stats", headers=user_headers).status_code == 403

    # Admin analytics include sentiment counts, negative %, and most common emotion.
    stats = client.get("/stats", headers=admin_headers).json()
    assert stats["total"] == 4
    assert stats["by_sentiment"] == {"Positive": 1, "Neutral": 1, "Negative": 2}
    assert stats["negative_percentage"] == 50.0
    assert stats["most_common_emotion"] == "Frustrated"
    assert stats["by_emotion"]["Frustrated"] == 2
    assert stats["by_emotion"]["Satisfied"] == 1
    assert stats["by_emotion"]["Neutral"] == 1


def test_user_summary_and_admin_trends_and_avg_resolution(
    client: TestClient,
    user_headers: dict[str, str],
    other_user_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    with patch("app.routes.tickets.triage_ticket") as mock_triage:
        mock_triage.side_effect = [
            TriageResult(
                summary="s1\ns2",
                category=TicketCategory.ACCOUNT,
                priority=TicketPriority.CRITICAL,
                sentiment=TicketSentiment.NEUTRAL,
                customer_emotion=CustomerEmotion.NEUTRAL,
                sentiment_score=0.0,
                triage_source=TriageSource.AI,
            ),
            TriageResult(
                summary="s1\ns2",
                category=TicketCategory.BILLING,
                priority=TicketPriority.MEDIUM,
                sentiment=TicketSentiment.NEGATIVE,
                customer_emotion=CustomerEmotion.FRUSTRATED,
                sentiment_score=-0.6,
                triage_source=TriageSource.AI,
            ),
            TriageResult(
                summary="s1\ns2",
                category=TicketCategory.OTHER,
                priority=TicketPriority.LOW,
                sentiment=TicketSentiment.POSITIVE,
                customer_emotion=CustomerEmotion.HAPPY,
                sentiment_score=0.8,
                triage_source=TriageSource.AI,
            ),
        ]
        t_alice = client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "Hacked", "description": "Unauthorized access."},
        ).json()
        client.post("/tickets", headers=user_headers, json={"title": "Bill", "description": "Frustrated."})
        client.post("/tickets", headers=other_user_headers, json={"title": "Thanks", "description": "Happy."})

    # Resolve one ticket so avg_resolution_hours is computed.
    client.patch(f"/tickets/{t_alice['id']}", headers=admin_headers, json={"status": "In Progress"})
    client.patch(f"/tickets/{t_alice['id']}", headers=admin_headers, json={"status": "Resolved"})

    # Regular user sees ONLY their own KPI card counts (never Bob's ticket).
    alice_summary = client.get("/tickets/summary", headers=user_headers).json()
    assert alice_summary == {
        "total": 2,
        "open_count": 1,
        "resolved_count": 1,
        "critical_count": 1,
    }

    # Unauthenticated returns 401.
    assert client.get("/tickets/summary").status_code == 401

    # Admin sees global summary and stats with monthly_trends + avg_resolution_hours.
    admin_summary = client.get("/tickets/summary", headers=admin_headers).json()
    assert admin_summary["total"] == 3

    stats = client.get("/stats", headers=admin_headers).json()
    assert len(stats["monthly_trends"]) == 1
    assert stats["monthly_trends"][0]["count"] == 3
    assert stats["avg_resolution_hours"] is not None
    assert stats["avg_resolution_hours"] >= 0.0


def test_migration_upgrades_old_priority_constraint_for_critical(tmp_path: Path) -> None:
    db_file = tmp_path / "pre_sentiment.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email VARCHAR(255) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            role VARCHAR(20) NOT NULL,
            token_version INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            title VARCHAR(200) NOT NULL,
            description TEXT NOT NULL,
            summary TEXT NOT NULL,
            category VARCHAR(20) NOT NULL,
            priority VARCHAR(10) NOT NULL CHECK (priority IN ('Low', 'Medium', 'High')),
            status VARCHAR(20) NOT NULL,
            triage_source VARCHAR(20) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE ticket_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            field_name VARCHAR(30) NOT NULL,
            old_value VARCHAR(50),
            new_value VARCHAR(50) NOT NULL,
            changed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            changed_by_email VARCHAR(255),
            changed_at DATETIME NOT NULL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO tickets (
            title, description, summary, category, priority, status,
            triage_source, created_at, updated_at
        ) VALUES (
            'Old high ticket', 'Legacy row', 'Old high ticket\nLegacy row',
            'Billing', 'High', 'Open', 'rule-based',
            '2026-12-01 10:00:00', '2026-12-01 10:00:00'
        )
        """
    )
    conn.execute(
        """
        INSERT INTO ticket_history (
            ticket_id, field_name, old_value, new_value, changed_by_email, changed_at
        ) VALUES (1, 'created', NULL, 'Open', 'legacy', '2026-12-01 10:00:00')
        """
    )
    conn.commit()
    conn.close()

    legacy_engine = create_engine(f"sqlite:///{db_file}")
    try:
        # Run twice to verify idempotency.
        migrate_database(legacy_engine)
        migrate_database(legacy_engine)

        with legacy_engine.begin() as check:
            # Existing ticket and its history row are preserved intact.
            old_row = check.execute(
                text(
                    "SELECT title, priority, recommended_priority, sentiment, customer_emotion, sentiment_score "
                    "FROM tickets WHERE id = 1"
                )
            ).fetchone()
            assert tuple(old_row) == ("Old high ticket", "High", "High", "Neutral", "Neutral", None)
            assert check.execute(text("SELECT COUNT(*) FROM ticket_history")).scalar() == 1

            # New Critical priority ticket can now be inserted without CHECK constraint errors.
            check.execute(
                text(
                    """
                    INSERT INTO tickets (
                        title, description, summary, category, priority, recommended_priority,
                        sentiment, customer_emotion, sentiment_score,
                        status, triage_source, created_at, updated_at
                    ) VALUES (
                        'Hacked account', 'Unauthorized login', 'Hacked account\nUnauthorized login',
                        'Account', 'Critical', 'Critical',
                        'Neutral', 'Neutral', 0.0,
                        'Open', 'ai', '2026-12-22 10:00:00', '2026-12-22 10:00:00'
                    )
                    """
                )
            )
            assert check.execute(text("SELECT COUNT(*) FROM tickets")).scalar() == 2
            assert check.execute(text("PRAGMA foreign_key_check")).fetchall() == []
    finally:
        legacy_engine.dispose()
