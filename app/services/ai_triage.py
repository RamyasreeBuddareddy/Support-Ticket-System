"""Groq API triage service with strict JSON output validation and timeout."""

import json
from typing import Optional

from groq import Groq

from app import config
from app.schemas.ticket import (
    TicketCategory,
    TicketPriority,
    TriageResult,
    TriageSource,
)

SYSTEM_PROMPT = """You are a customer support ticket triage assistant.
Read the ticket title and description, then respond with ONLY a valid JSON object
matching this exact schema:
{
  "summary": "Line 1: short summary of the problem.\\nLine 2: key impact or detail.",
  "category": "Billing | Technical | Account | Delivery | Other",
  "priority": "Low | Medium | High"
}

Rules:
- `summary` must be concise, exactly 2 lines separated by a newline character (\\n).
- `category` must be one of: Billing, Technical, Account, Delivery, Other.
- `priority` must be one of: Low, Medium, High.
- Do not include markdown fences or any text outside the JSON object.
"""


def _normalize_summary(raw_summary: object) -> str:
    """Validate and keep at most 2 clean non-empty lines for the summary."""
    if not isinstance(raw_summary, str):
        raise ValueError("AI response field 'summary' must be a string.")

    lines = [line.strip() for line in raw_summary.replace("\r\n", "\n").split("\n") if line.strip()]
    if not lines:
        raise ValueError("AI response field 'summary' must not be empty.")

    # Keep at most 2 lines so the UI consistently displays a 2-line summary.
    return "\n".join(lines[:2])


def triage_with_groq(
    title: str,
    description: str,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    timeout: Optional[float] = None,
) -> TriageResult:
    """Call Groq to triage a ticket and validate the returned JSON strictly.

    Raises ValueError on missing API key or invalid output, and lets network /
    timeout / API errors bubble up so the caller can trigger the fallback.
    """
    resolved_key = (config.GROQ_API_KEY if api_key is None else api_key).strip()
    resolved_model = (config.GROQ_MODEL if model is None else model).strip()
    resolved_timeout = config.GROQ_TIMEOUT_SECONDS if timeout is None else timeout

    if not resolved_key:
        raise ValueError("GROQ_API_KEY is not set.")
    if not resolved_model:
        raise ValueError("GROQ_MODEL is not set.")

    # max_retries=0 ensures a slow or failing API call cannot hang ticket creation.
    client = Groq(
        api_key=resolved_key,
        timeout=resolved_timeout,
        max_retries=0,
    )

    user_message = f"Ticket Title: {title}\nTicket Description: {description}"

    completion = client.chat.completions.create(
        model=resolved_model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    )

    content = completion.choices[0].message.content
    if not content or not isinstance(content, str):
        raise ValueError("Groq returned an empty response.")

    # Raises json.JSONDecodeError if the model did not return valid JSON.
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("Groq JSON response must be an object.")

    summary = _normalize_summary(data.get("summary"))
    # Enum conversion strictly rejects unexpected category or priority strings.
    category = TicketCategory(data.get("category"))
    priority = TicketPriority(data.get("priority"))

    return TriageResult(
        summary=summary,
        category=category,
        priority=priority,
        triage_source=TriageSource.AI,
    )
