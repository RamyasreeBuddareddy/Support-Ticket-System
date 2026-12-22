"""API, validation, status-flow, history, pagination, timezone, and stats tests."""

from datetime import datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.ticket_history import TicketHistory
from app.schemas.ticket import (
    MAX_DESCRIPTION_LENGTH,
    MAX_TITLE_LENGTH,
    TicketCategory,
    TicketPriority,
    TriageResult,
    TriageSource,
)


def _mock_ai_result(
    category: TicketCategory = TicketCategory.BILLING,
    priority: TicketPriority = TicketPriority.HIGH,
    summary: str = "Customer was charged twice.\nRefund is requested immediately.",
) -> TriageResult:
    return TriageResult(
        summary=summary,
        category=category,
        priority=priority,
        triage_source=TriageSource.AI,
    )


def test_create_ticket_uses_ai_triage_and_records_history(
    client: TestClient,
    user_headers: dict[str, str],
) -> None:
    with patch("app.routes.tickets.triage_ticket", return_value=_mock_ai_result()):
        response = client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "  Double charged  ", "description": "  Paid twice for invoice #42  "},
        )

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Double charged"
    assert data["description"] == "Paid twice for invoice #42"
    assert data["category"] == "Billing"
    assert data["priority"] == "High"
    assert data["status"] == "Open"
    assert data["triage_source"] == "ai"
    assert data["owner_email"] == "alice@example.com"
    assert len(data["summary"].splitlines()) == 2
    assert len(data["history"]) == 1
    assert data["history"][0]["field_name"] == "created"
    assert data["history"][0]["old_value"] is None
    assert data["history"][0]["new_value"] == "Open"


def test_create_ticket_falls_back_when_ai_fails(
    client: TestClient,
    user_headers: dict[str, str],
) -> None:
    with patch("app.services.ai_triage.Groq", side_effect=TimeoutError("Groq timed out")):
        with patch("app.services.ai_triage.config.GROQ_API_KEY", "test-key"):
            response = client.post(
                "/tickets",
                headers=user_headers,
                json={
                    "title": "App crashes on launch",
                    "description": "Getting error 500 immediately after opening the app.",
                },
            )

    assert response.status_code == 201
    data = response.json()
    assert data["triage_source"] == "rule-based"
    assert data["category"] == "Technical"
    assert data["status"] == "Open"


def test_validation_rejects_blank_and_oversized_inputs(
    client: TestClient,
    user_headers: dict[str, str],
) -> None:
    assert (
        client.post("/tickets", headers=user_headers, json={"title": "   ", "description": "Valid"}).status_code
        == 422
    )
    assert (
        client.post("/tickets", headers=user_headers, json={"title": "Valid", "description": "\n\t  "}).status_code
        == 422
    )
    assert (
        client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "a" * (MAX_TITLE_LENGTH + 1), "description": "Valid"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "Valid", "description": "a" * (MAX_DESCRIPTION_LENGTH + 1)},
        ).status_code
        == 422
    )


def test_get_ticket_and_404(client: TestClient, admin_headers: dict[str, str]) -> None:
    with patch("app.routes.tickets.triage_ticket", return_value=_mock_ai_result()):
        created = client.post(
            "/tickets",
            headers=admin_headers,
            json={"title": "Invoice missing", "description": "Cannot download last month invoice."},
        ).json()

    found = client.get(f"/tickets/{created['id']}", headers=admin_headers)
    assert found.status_code == 200
    assert found.json()["id"] == created["id"]

    missing = client.get("/tickets/99999", headers=admin_headers)
    assert missing.status_code == 404
    assert "not found" in missing.json()["detail"].lower()


def test_strict_status_flow_override_and_history_tracking(
    client: TestClient,
    user_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    with patch("app.routes.tickets.triage_ticket", return_value=_mock_ai_result()):
        ticket = client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "Cannot pay", "description": "Checkout failed for my order."},
        ).json()

    tid = ticket["id"]
    assert ticket["triage_source"] == "ai"

    # Skipping Open -> Resolved is rejected with 400.
    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={"status": "Resolved"}).status_code == 400

    # Valid Open -> In Progress + manual category/priority override.
    step1 = client.patch(
        f"/tickets/{tid}",
        headers=admin_headers,
        json={"status": "In Progress", "category": "Technical", "priority": "Medium"},
    )
    assert step1.status_code == 200
    body1 = step1.json()
    assert body1["status"] == "In Progress"
    assert body1["category"] == "Technical"
    assert body1["priority"] == "Medium"
    assert body1["triage_source"] == "ai"

    # Repeating the exact same values should NOT add noisy duplicate history entries.
    noop = client.patch(
        f"/tickets/{tid}",
        headers=admin_headers,
        json={"category": "Technical", "priority": "Medium"},
    )
    assert noop.status_code == 200
    assert len(noop.json()["history"]) == 4  # created + status + category + priority

    # Going backward In Progress -> Open is rejected with 400.
    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={"status": "Open"}).status_code == 400

    # Valid In Progress -> Resolved.
    step2 = client.patch(f"/tickets/{tid}", headers=admin_headers, json={"status": "Resolved"})
    assert step2.status_code == 200
    assert step2.json()["status"] == "Resolved"

    # Going backward from Resolved is rejected with 400.
    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={"status": "In Progress"}).status_code == 400
    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={"status": "Open"}).status_code == 400

    # Check history endpoint matches recorded old/new values in chronological order.
    history_resp = client.get(f"/tickets/{tid}/history", headers=user_headers)
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert [(h["field_name"], h["old_value"], h["new_value"]) for h in history] == [
        ("created", None, "Open"),
        ("status", "Open", "In Progress"),
        ("category", "Billing", "Technical"),
        ("priority", "High", "Medium"),
        ("status", "In Progress", "Resolved"),
    ]
    assert history[1]["changed_by_email"] == "admin@example.com"


def test_patch_validation_errors(client: TestClient, admin_headers: dict[str, str]) -> None:
    with patch("app.routes.tickets.triage_ticket", return_value=_mock_ai_result()):
        tid = client.post(
            "/tickets",
            headers=admin_headers,
            json={"title": "Test", "description": "Test desc"},
        ).json()["id"]

    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={}).status_code == 400
    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={"status": None}).status_code == 400
    assert client.patch(f"/tickets/{tid}", headers=admin_headers, json={"category": "Unknown"}).status_code == 422
    assert client.patch("/tickets/99999", headers=admin_headers, json={"priority": "Low"}).status_code == 404


def test_filter_search_and_stats(client: TestClient, admin_headers: dict[str, str]) -> None:
    with patch("app.routes.tickets.triage_ticket") as mock_triage:
        mock_triage.side_effect = [
            _mock_ai_result(TicketCategory.BILLING, TicketPriority.HIGH, "Invoice error.\nCharged twice."),
            _mock_ai_result(TicketCategory.DELIVERY, TicketPriority.LOW, "Parcel delayed.\nCourier late."),
            _mock_ai_result(TicketCategory.TECHNICAL, TicketPriority.MEDIUM, "App freeze.\nCrashes on save."),
        ]
        t1 = client.post("/tickets", headers=admin_headers, json={"title": "Card charge", "description": "Extra fee"}).json()
        client.post("/tickets", headers=admin_headers, json={"title": "Late box", "description": "Tracking stuck"}).json()
        client.post("/tickets", headers=admin_headers, json={"title": "Bug report", "description": "Crash on Android"}).json()

    client.patch(f"/tickets/{t1['id']}", headers=admin_headers, json={"status": "In Progress"})

    assert client.get("/tickets?status=In Progress", headers=admin_headers).json()["total"] == 1
    assert client.get("/tickets?category=Delivery", headers=admin_headers).json()["total"] == 1
    assert client.get("/tickets?priority=Medium", headers=admin_headers).json()["total"] == 1
    assert client.get("/tickets?search=TRACKING", headers=admin_headers).json()["total"] == 1
    assert client.get("/tickets?search=courier", headers=admin_headers).json()["total"] == 1
    assert client.get("/tickets?category=Billing&priority=Low", headers=admin_headers).json()["total"] == 0

    stats = client.get("/stats", headers=admin_headers).json()
    assert stats["total"] == 3
    assert stats["by_status"] == {"Open": 2, "In Progress": 1, "Resolved": 0}
    assert stats["by_category"] == {
        "Billing": 1,
        "Technical": 1,
        "Account": 0,
        "Delivery": 1,
        "Other": 0,
    }
    assert stats["by_priority"] == {"Low": 1, "Medium": 1, "High": 1, "Critical": 0}


def test_pagination_with_filters_and_bounds(client: TestClient, user_headers: dict[str, str]) -> None:
    with patch("app.routes.tickets.triage_ticket") as mock_triage:
        mock_triage.side_effect = [
            _mock_ai_result(
                TicketCategory.BILLING if i % 2 == 0 else TicketCategory.TECHNICAL,
                TicketPriority.MEDIUM,
                f"Summary line 1 for {i}.\nSummary line 2.",
            )
            for i in range(12)
        ]
        for i in range(12):
            r = client.post(
                "/tickets",
                headers=user_headers,
                json={"title": f"Ticket {i}", "description": f"Issue number {i}"},
            )
            assert r.status_code == 201

    # Default pagination: page=1, page_size=10
    p1 = client.get("/tickets", headers=user_headers).json()
    assert p1["total"] == 12
    assert p1["page"] == 1
    assert p1["page_size"] == 10
    assert p1["total_pages"] == 2
    assert len(p1["items"]) == 10

    p2 = client.get("/tickets?page=2&page_size=10", headers=user_headers).json()
    assert p2["total"] == 12
    assert p2["page"] == 2
    assert len(p2["items"]) == 2
    # No overlap between page 1 and page 2.
    assert {t["id"] for t in p1["items"]}.isdisjoint({t["id"] for t in p2["items"]})

    # Pagination combined with category filter (6 Billing tickets).
    filtered = client.get(
        "/tickets?category=Billing&page=2&page_size=4",
        headers=user_headers,
    ).json()
    assert filtered["total"] == 6
    assert filtered["total_pages"] == 2
    assert len(filtered["items"]) == 2

    # Validation limits: page >= 1 and 1 <= page_size <= 50.
    assert client.get("/tickets?page=0", headers=user_headers).status_code == 422
    assert client.get("/tickets?page_size=0", headers=user_headers).status_code == 422
    assert client.get("/tickets?page_size=51", headers=user_headers).status_code == 422


def test_delete_ticket_cascades_history(
    client: TestClient,
    admin_headers: dict[str, str],
    db_session: Session,
) -> None:
    with patch("app.routes.tickets.triage_ticket", return_value=_mock_ai_result()):
        tid = client.post(
            "/tickets",
            headers=admin_headers,
            json={"title": "Delete me", "description": "Temporary"},
        ).json()["id"]

    assert db_session.query(TicketHistory).filter(TicketHistory.ticket_id == tid).count() == 1
    assert client.delete(f"/tickets/{tid}", headers=admin_headers).status_code == 204
    assert client.get(f"/tickets/{tid}", headers=admin_headers).status_code == 404
    assert client.delete(f"/tickets/{tid}", headers=admin_headers).status_code == 404
    assert db_session.query(TicketHistory).filter(TicketHistory.ticket_id == tid).count() == 0


def test_timestamps_include_utc_timezone_marker(
    client: TestClient,
    user_headers: dict[str, str],
) -> None:
    with patch("app.routes.tickets.triage_ticket", return_value=_mock_ai_result()):
        created = client.post(
            "/tickets",
            headers=user_headers,
            json={"title": "Timezone test", "description": "Checking UTC offset in API output."},
        ).json()

    fetched = client.get(f"/tickets/{created['id']}", headers=user_headers).json()
    for payload in (created, fetched):
        for field in ("created_at", "updated_at"):
            value = payload[field]
            assert value.endswith(("Z", "+00:00")), f"{field} missing UTC marker: {value}"
            parsed = datetime.fromisoformat(value)
            assert parsed.utcoffset() == timedelta(0)
        changed_at = payload["history"][0]["changed_at"]
        assert changed_at.endswith(("Z", "+00:00"))
        assert datetime.fromisoformat(changed_at).utcoffset() == timedelta(0)


def test_frontend_and_static_assets_served(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "TIKUVO" in page.text
    assert "Intelligent Support, Made Simple." in page.text
    assert "theme-toggle-btn" in page.text
    assert client.get("/static/tikuvo-logo.svg").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    js = client.get("/static/app.js")
    assert js.status_code == 200
    code_lines = [ln for ln in js.text.splitlines() if not ln.strip().startswith("*")]
    assert not any("innerHTML" in ln for ln in code_lines)
