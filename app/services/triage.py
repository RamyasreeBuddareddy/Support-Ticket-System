"""Orchestrator that tries Groq AI triage and falls back to keyword rules."""

import logging

from app.schemas.ticket import TriageResult
from app.services.ai_triage import triage_with_groq
from app.services.fallback_triage import triage_with_rules

logger = logging.getLogger(__name__)


def triage_ticket(title: str, description: str) -> TriageResult:
    """Triage a ticket using AI first, falling back to rules on any failure."""
    try:
        return triage_with_groq(title, description)
    except Exception as exc:
        # Never log the API key; log only the error type and message.
        logger.warning(
            "AI triage failed (%s: %s). Falling back to rule-based triage.",
            type(exc).__name__,
            exc,
        )
        return triage_with_rules(title, description)
