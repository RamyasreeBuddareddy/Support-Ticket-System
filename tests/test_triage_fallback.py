"""Unit tests for Groq AI triage parsing, timeout handling, and keyword fallback."""

import json
from unittest.mock import MagicMock, patch

from app.schemas.ticket import TicketCategory, TicketPriority, TriageSource
from app.services.fallback_triage import triage_with_rules
from app.services.triage import triage_ticket


def _make_fake_completion(content: str | None) -> MagicMock:
    completion = MagicMock()
    completion.choices[0].message.content = content
    return completion


def test_ai_triage_success_and_timeout_passed() -> None:
    payload = json.dumps(
        {
            "summary": "Line 1: Payment failed twice.\nLine 2: Customer needs a refund.\nLine 3: Ignored.",
            "category": "Billing",
            "priority": "High",
        }
    )

    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.config.GROQ_MODEL", "llama-3.1-8b-instant"),
        patch("app.services.ai_triage.config.GROQ_TIMEOUT_SECONDS", 7.5),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(payload)
        result = triage_ticket("Double charge", "Charged twice on checkout")

    assert result.triage_source == TriageSource.AI
    assert result.category == TicketCategory.BILLING
    assert result.priority == TicketPriority.HIGH
    # Normalized to at most 2 lines.
    assert len(result.summary.splitlines()) == 2
    assert mock_groq.call_args.kwargs["timeout"] == 7.5
    assert mock_groq.call_args.kwargs["max_retries"] == 0


def test_missing_api_key_uses_fallback() -> None:
    with patch("app.services.ai_triage.config.GROQ_API_KEY", ""):
        result = triage_ticket("Password reset", "Cannot login to my account")

    assert result.triage_source == TriageSource.RULE_BASED
    assert result.category == TicketCategory.ACCOUNT


def test_timeout_uses_fallback() -> None:
    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.side_effect = TimeoutError("Timed out")
        result = triage_ticket("Late delivery", "My parcel has not arrived")

    assert result.triage_source == TriageSource.RULE_BASED
    assert result.category == TicketCategory.DELIVERY


def test_invalid_json_uses_fallback() -> None:
    with (
        patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
        patch("app.services.ai_triage.Groq") as mock_groq,
    ):
        mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(
            "Sorry, I cannot help with that."
        )
        result = triage_ticket("Website crash", "Error 500 when saving profile")

    assert result.triage_source == TriageSource.RULE_BASED
    assert result.category == TicketCategory.TECHNICAL


def test_invalid_category_or_priority_uses_fallback() -> None:
    bad_outputs = [
        json.dumps({"summary": "A\nB", "category": "Shipping", "priority": "High"}),
        json.dumps({"summary": "A\nB", "category": "Billing", "priority": "Critical"}),
        json.dumps({"summary": "   ", "category": "Billing", "priority": "High"}),
        json.dumps(["not", "an", "object"]),
        None,
    ]
    for bad in bad_outputs:
        with (
            patch("app.services.ai_triage.config.GROQ_API_KEY", "fake-key"),
            patch("app.services.ai_triage.Groq") as mock_groq,
        ):
            mock_groq.return_value.chat.completions.create.return_value = _make_fake_completion(bad)
            result = triage_ticket("Refund needed", "Please refund my payment invoice")
        assert result.triage_source == TriageSource.RULE_BASED
        assert result.category == TicketCategory.BILLING


def test_rule_based_categories_priorities_and_word_boundaries() -> None:
    billing = triage_with_rules("Refund invoice", "I was charged twice on my credit card")
    assert billing.category == TicketCategory.BILLING
    assert billing.priority == TicketPriority.HIGH
    assert len(billing.summary.splitlines()) == 2

    technical = triage_with_rules("Server error 500", "The website keeps crashing")
    assert technical.category == TicketCategory.TECHNICAL

    account = triage_with_rules("Locked out", "My account OTP verification failed")
    assert account.category == TicketCategory.ACCOUNT
    assert account.priority == TicketPriority.HIGH

    delivery = triage_with_rules("Damaged parcel", "Courier delivered a broken shipment")
    assert delivery.category == TicketCategory.DELIVERY

    # "happy" contains "app", so word-boundary matching must NOT classify it as Technical.
    other = triage_with_rules("Happy note", "Just wondering about your company history")
    assert other.category == TicketCategory.OTHER
    assert other.priority == TicketPriority.LOW
