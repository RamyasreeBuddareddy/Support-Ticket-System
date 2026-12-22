"""Keyword-based fallback triage and sentiment service used when Groq AI fails."""

import re

from app.schemas.ticket import (
    CustomerEmotion,
    TicketCategory,
    TicketPriority,
    TicketSentiment,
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
        "compromised",
        "unauthorized",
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

# Issue/security/impact-driven priority rules (independent of customer sentiment tone).
CRITICAL_PRIORITY_KEYWORDS: list[str] = [
    "hacked",
    "account takeover",
    "compromised",
    "unauthorized access",
    "unauthorized transaction",
    "security breach",
    "data breach",
    "data leak",
    "fraud",
    "stolen account",
    "ransomware",
    "phishing",
    "production outage",
    "system outage",
    "complete outage",
    "total outage",
    "payment gateway down",
    "all users down",
]

HIGH_PRIORITY_KEYWORDS: list[str] = [
    "urgent",
    "asap",
    "immediately",
    "critical",
    "outage",
    "down",
    "unauthorized",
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
    "error 500",
    "500",
    "crash",
    "crashes",
    "crashed",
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
    "thank you",
    "thanks",
    "appreciate",
    "great service",
    "love the",
]

# Emotion rules reflect explicit tone/wording ONLY — never factual issue terms
# like "not working", "double charged", "error", or security terms like "hacked".
ANGRY_EMOTION_KEYWORDS: list[str] = [
    "furious",
    "outraged",
    "unacceptable",
    "ridiculous",
    "scam",
    "worst",
    "terrible",
    "horrible",
    "angry",
    "disgusted",
    "hate",
    "pathetic",
    "lawsuit",
    "theft",
    "cheated",
]

FRUSTRATED_EMOTION_KEYWORDS: list[str] = [
    "frustrated",
    "frustrating",
    "extremely frustrated",
    "annoyed",
    "annoying",
    "fed up",
    "tired of",
    "still broken",
    "still not",
    "keeps crashing",
    "keep crashing",
    "several times",
    "multiple times",
    "nobody has fixed",
    "no one has fixed",
    "no response",
    "useless",
    "stuck",
    "disappointed",
    "disappointing",
]

WORRIED_EMOTION_KEYWORDS: list[str] = [
    "worried",
    "concerned",
    "anxious",
    "afraid",
    "scared",
    "nervous",
    "panic",
    "suspicious",
    "missing money",
    "lost my",
]

HAPPY_EMOTION_KEYWORDS: list[str] = [
    "love",
    "awesome",
    "amazing",
    "fantastic",
    "excellent",
    "wonderful",
    "happy",
    "delighted",
    "brilliant",
    "best",
]

SATISFIED_EMOTION_KEYWORDS: list[str] = [
    "thank you",
    "thanks",
    "thankful",
    "appreciate",
    "satisfied",
    "helpful",
    "great support",
    "good job",
    "works great",
    "working great",
    "pleased",
    "smooth",
    "great",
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
    """Assign priority based on security risk, urgency, and impact (not tone alone)."""
    if _count_keyword_matches(text, CRITICAL_PRIORITY_KEYWORDS) > 0:
        return TicketPriority.CRITICAL
    if _count_keyword_matches(text, HIGH_PRIORITY_KEYWORDS) > 0:
        return TicketPriority.HIGH
    if _count_keyword_matches(text, LOW_PRIORITY_KEYWORDS) > 0:
        return TicketPriority.LOW
    return TicketPriority.MEDIUM


def _classify_sentiment(text: str) -> tuple[TicketSentiment, CustomerEmotion, float]:
    """Detect customer sentiment, emotion, and a conservative fallback score (-1.0 to 1.0).

    Negative emotion cues take precedence over positive cues in mixed complaints.
    """
    if _count_keyword_matches(text, ANGRY_EMOTION_KEYWORDS) > 0:
        return TicketSentiment.NEGATIVE, CustomerEmotion.ANGRY, -0.85
    if _count_keyword_matches(text, FRUSTRATED_EMOTION_KEYWORDS) > 0:
        return TicketSentiment.NEGATIVE, CustomerEmotion.FRUSTRATED, -0.6
    if _count_keyword_matches(text, WORRIED_EMOTION_KEYWORDS) > 0:
        return TicketSentiment.NEGATIVE, CustomerEmotion.WORRIED, -0.45
    if _count_keyword_matches(text, HAPPY_EMOTION_KEYWORDS) > 0:
        return TicketSentiment.POSITIVE, CustomerEmotion.HAPPY, 0.8
    if _count_keyword_matches(text, SATISFIED_EMOTION_KEYWORDS) > 0:
        return TicketSentiment.POSITIVE, CustomerEmotion.SATISFIED, 0.55
    return TicketSentiment.NEUTRAL, CustomerEmotion.NEUTRAL, 0.0


def triage_with_rules(title: str, description: str) -> TriageResult:
    """Triage a support ticket and detect sentiment using deterministic keyword rules."""
    combined_text = f"{title} {description}".lower()
    sentiment, emotion, score = _classify_sentiment(combined_text)
    return TriageResult(
        summary=_build_two_line_summary(title, description),
        category=_classify_category(combined_text),
        priority=_classify_priority(combined_text),
        sentiment=sentiment,
        customer_emotion=emotion,
        sentiment_score=score,
        triage_source=TriageSource.RULE_BASED,
    )
