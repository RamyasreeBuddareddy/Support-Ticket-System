"""Application configuration loaded from environment variables (.env)."""

import os
from dotenv import load_dotenv

# Read key=value pairs from .env into os.environ (does not override existing env vars).
load_dotenv()

DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./tickets.db")

# Groq settings (AI ticket triage).
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
GROQ_TIMEOUT_SECONDS: float = float(os.getenv("GROQ_TIMEOUT_SECONDS", "10"))

# JWT authentication settings (secret MUST come from .env, never hard-coded).
JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM: str = "HS256"
JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

# SMTP settings for "Forgot password" email OTP (secrets loaded from .env only).
SMTP_HOST: str = os.getenv("SMTP_HOST", "")
SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER: str = os.getenv("SMTP_USER", "")
SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM: str = os.getenv("SMTP_FROM", "")
SMTP_TIMEOUT_SECONDS: float = float(os.getenv("SMTP_TIMEOUT_SECONDS", "10"))

# Password reset OTP security limits.
OTP_EXPIRE_MINUTES: int = 10
OTP_MAX_ATTEMPTS: int = 5
OTP_COOLDOWN_SECONDS: int = 60
OTP_MAX_REQUESTS_PER_HOUR: int = 5
