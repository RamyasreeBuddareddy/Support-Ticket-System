"""Helpers for generating, hashing, verifying, and rate-limiting password reset OTPs."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import threading
import time

from app import config

# Simple in-memory per-email rate limiter (keyed by SHA-256 of normalized email).
# In a multi-worker production deployment, move this state to Redis or a DB table.
_RATE_LIMIT_LOCK = threading.Lock()
_REQUEST_TIMESTAMPS: dict[str, list[float]] = {}


def generate_otp_code() -> str:
    """Generate a cryptographically random 6-digit code (zero-padded)."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp_code(user_id: int, otp_code: str) -> str:
    """Hash an OTP with HMAC-SHA256 using the server's JWT_SECRET_KEY + user_id."""
    secret = config.JWT_SECRET_KEY.strip()
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY is required to hash password reset OTPs.")
    message = f"{user_id}:{otp_code}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_otp_hash(user_id: int, otp_code: str, stored_hash: str) -> bool:
    """Constant-time verification of an OTP code against its stored HMAC hash."""
    candidate_hash = hash_otp_code(user_id, otp_code)
    return hmac.compare_digest(candidate_hash, stored_hash)


def ensure_utc(value: datetime) -> datetime:
    """Re-attach UTC to naive datetimes returned by SQLite."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def is_rate_limited(email: str, now_ts: float | None = None) -> bool:
    """Enforce per-email cooldown (60s) and hourly cap (5 requests/hour).

    Called for BOTH registered and unregistered emails so attackers cannot tell
    whether an email exists by watching for 429 responses.
    """
    current = time.time() if now_ts is None else now_ts
    email_key = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()
    hour_ago = current - 3600

    with _RATE_LIMIT_LOCK:
        history = [ts for ts in _REQUEST_TIMESTAMPS.get(email_key, []) if ts > hour_ago]

        if history and (current - history[-1]) < config.OTP_COOLDOWN_SECONDS:
            _REQUEST_TIMESTAMPS[email_key] = history
            return True

        if len(history) >= config.OTP_MAX_REQUESTS_PER_HOUR:
            _REQUEST_TIMESTAMPS[email_key] = history
            return True

        history.append(current)
        _REQUEST_TIMESTAMPS[email_key] = history
        return False


def clear_rate_limits() -> None:
    """Clear in-memory rate limit state (used by pytest fixtures)."""
    with _RATE_LIMIT_LOCK:
        _REQUEST_TIMESTAMPS.clear()


def otp_expiry_from(now: datetime) -> datetime:
    """Return the UTC expiration timestamp for a newly issued OTP."""
    return now + timedelta(minutes=config.OTP_EXPIRE_MINUTES)
