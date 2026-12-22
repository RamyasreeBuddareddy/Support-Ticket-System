"""Keyword-based fallback triage service used when the Groq AI call fails."""

import re

from app.schemas.ticket import (
    TicketCategory,
    TicketPriority,
    TriageResult,
    TriageSource,
)

# Keywords mapped to each support category (checked with word boundaries).
CATEGORY_KEYWORDS: dict[TicketCategory, list[str]] = {
    TicketCategory.BILLING: [
        "refund",
        "charge",
        "charged",
        "double charge",
        "double charged",
        "charged twice",
        "overcharged",
        "invoice",
        "bill",
        "billing",
        "payment",
        "paid",
        "credit card",
        "debit card",
        "upi",
        "subscription",
        "receipt",
        "transaction",
        "price",
    ],
    TicketCategory.TECHNICAL: [
        "crash",
        "crashes",
        "crashed",
        "error",
        "bug",
        "broken",
        "freeze",
        "freezing",
        "slow",
        "timeout",
        "500",
        "404",
        "not working",
        "glitch",
        "lag",
        "outage",
        "server",
        "website",
        "app",
        "failed to load",
    ],
    TicketCategory.ACCOUNT: [
        "login",
        "log in",
        "sign in",
        "signin",
        "password",
        "reset",
        "locked",
        "account",
        "email",
        "otp",
        "2fa",
        "mfa",
        "verification",
        "verify",
        "suspended",
        "banned",
        "profile",
        "hacked",
        "username",
    ],
    TicketCategory.DELIVERY: [
        "delivery",
        "delivered",
        "shipping",
        "shipped",
        "shipment",
        "package",
        "parcel",
        "courier",
        "tracking",
        "delayed",
        "late",
        "missing item",
        "wrong item",
        "damaged",
        "dispatch",
        "never arrived",
    ],
}

HIGH_PRIORITY_KEYWORDS: list[str] = [
    "urgent",
    "asap",
    "immediately",
    "critical",
    "outage",
    "down",
    "hacked",
    "unauthorized",
    "fraud",
    "double charged",
    "charged twice",
    "emergency",
    "locked out",
    "cannot login",
    "can't login",
    "blocked",
    "security",
    "lost money",
    "severe",
]

LOW_PRIORITY_KEYWORDS: list[str] = [
    "suggestion",
    "feature",
    "feedback",
    "how do i",
    "how to",
    "minor",
    "cosmetic",
    "typo",
    "inquiry",
    "just wondering",
    "small issue",
    "question",
]


def _count_keyword_matches(text: str, keywords: list[str]) -> int:
    """Count how many keywords appear in `text` using word-boundary matching."""
    count = 0
    for keyword in keywords:
        # Word boundaries prevent false matches like "app" inside "happy".
        pattern = rf"\b{re.escape(keyword)}\b"
        if re.search(pattern, text):
            count += 1
    return count


def _build_two_line_summary(title: str, description: str) -> str:
    """Create a simple, readable 2-line fallback summary."""
    clean_title = " ".join(title.split())
    if len(clean_title) > 120:
        clean_title = clean_title[:117] + "..."

    clean_desc = " ".join(description.split())
    # Grab the first sentence if reasonably short; otherwise truncate.
    first_sentence = re.split(r"(?<=[.!?])\s+", clean_desc, maxsplit=1)[0]
    if len(first_sentence) > 160:
        first_sentence = first_sentence[:157] + "..."

    return f"Issue: {clean_title}\nDetails: {first_sentence}"


def _classify_category(text: str) -> TicketCategory:
    """Pick the category with the most keyword matches, or Other if none match."""
    best_category = TicketCategory.OTHER
    best_score = 0

    for category, keywords in CATEGORY_KEYWORDS.items():
        score = _count_keyword_matches(text, keywords)
        if score > best_score:
            best_score = score
            best_category = category

    return best_category


def _classify_priority(text: str) -> TicketPriority:
    """Assign High for urgent signals, Low for minor questions, else Medium."""
    if _count_keyword_matches(text, HIGH_PRIORITY_KEYWORDS) > 0:
        return TicketPriority.HIGH
    if _count_keyword_matches(text, LOW_PRIORITY_KEYWORDS) > 0:
        return TicketPriority.LOW
    return TicketPriority.MEDIUM


def triage_with_rules(title: str, description: str) -> TriageResult:
    """Triage a support ticket using deterministic keyword rules."""
    combined_text = f"{title} {description}".lower()
    return TriageResult(
        summary=_build_two_line_summary(title, description),
        category=_classify_category(combined_text),
        priority=_classify_priority(combined_text),
        triage_source=TriageSource.RULE_BASED,
    )
