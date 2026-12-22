"""Groq API triage & sentiment analysis service with Pydantic validation and timeout."""

import json
from typing import Optional

from groq import Groq

from app import config
from app.schemas.ticket import (
    AITriagePayload,
    TriageResult,
    TriageSource,
)

SYSTEM_PROMPT = """You are a customer support ticket triage and sentiment analysis assistant.
Read the ticket title and description, then respond with ONLY a valid JSON object
matching this exact schema:
{
  "summary": "Line 1: short summary of the problem.\\nLine 2: key impact or detail.",
  "category": "Billing | Technical | Account | Delivery | Other",
  "priority": "Low | Medium | High | Critical",
  "sentiment": "Positive | Neutral | Negative",
  "customer_emotion": "Happy | Satisfied | Neutral | Frustrated | Angry | Worried",
  "sentiment_score": 0.0
}

Rules:
- `summary` must be concise, exactly 2 lines separated by a newline character (\\n).
- `category` must be one of: Billing, Technical, Account, Delivery, Other.
- `priority` must be one of: Low, Medium, High, Critical.
- `sentiment` must be one of: Positive, Neutral, Negative.
- `customer_emotion` must be one of: Happy, Satisfied, Neutral, Frustrated, Angry, Worried.
- `sentiment_score` must be a number from -1.0 (very negative) to 1.0 (very positive), or null if uncertain.
- IMPORTANT — Sentiment vs. Problem Reporting:
  * Distinguish factual problem reporting from emotional dissatisfaction.
  * A customer calmly reporting a technical, billing, account, or delivery issue and asking
    for help is "Neutral" sentiment (emotion: "Neutral"), NOT "Negative" or "Frustrated".
  * Use "Negative" ONLY when the message clearly expresses dissatisfaction, anger,
    frustration, disappointment, or worry.
  * Use "Positive" when the message expresses thanks, praise, satisfaction, or happiness.
  * Do NOT confuse ticket urgency with customer sentiment.
- IMPORTANT — Priority vs. Sentiment:
  * Sentiment alone must NOT determine priority. Consider the actual issue,
    security risks, urgency, and impact:
  * A calm/neutral report of account hacking, unauthorized access, fraud, data breach,
    or complete production outage MUST be rated "Critical" even if sentiment is "Neutral".
  * Urgent billing/login blockers or crashes affecting usage are "High".
  * Standard bugs, invoice download issues, or delivery delays are "Medium".
  * Polite feature requests, questions, or minor cosmetic typos are "Low" (even if the user sounds annoyed).
- Examples:
  * "I am unable to download my monthly invoice. Please check this issue."
    -> category: "Billing", priority: "Medium", sentiment: "Neutral", customer_emotion: "Neutral", sentiment_score: 0.0
  * "I am extremely frustrated. I have reported this issue several times and nobody has fixed it."
    -> sentiment: "Negative", customer_emotion: "Frustrated", sentiment_score: -0.75
  * "My account was hacked yesterday. Please check access logs."
    -> category: "Account", priority: "Critical", sentiment: "Neutral", customer_emotion: "Neutral", sentiment_score: 0.0
  * "Thank you for the fast help, everything works great!"
    -> sentiment: "Positive", customer_emotion: "Satisfied", sentiment_score: 0.75
- Do not include markdown fences or any text outside the JSON object.
"""


def triage_with_groq(
    title: str,
    description: str,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    timeout: Optional[float] = None,
) -> TriageResult:
    """Call Groq to triage a ticket, analyze sentiment, and validate JSON with Pydantic.

    Raises ValueError/ValidationError on missing key or invalid output, and lets
    network / timeout / API errors bubble up so the caller triggers the fallback.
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

    # Strictly validate all fields, enums, and sentiment_score bounds using Pydantic.
    parsed = AITriagePayload.model_validate(data)

    return TriageResult(
        summary=parsed.summary,
        category=parsed.category,
        priority=parsed.priority,
        sentiment=parsed.sentiment,
        customer_emotion=parsed.customer_emotion,
        sentiment_score=parsed.sentiment_score,
        triage_source=TriageSource.AI,
    )
