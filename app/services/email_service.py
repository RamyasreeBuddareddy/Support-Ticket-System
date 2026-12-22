"""SMTP email sender using Python's built-in smtplib with TLS (STARTTLS)."""

from email.message import EmailMessage
import smtplib
import ssl

from app import config


def is_smtp_configured() -> bool:
    """Return True when the required SMTP settings are present in .env."""
    return bool(
        config.SMTP_HOST.strip()
        and config.SMTP_FROM.strip()
        and config.SMTP_PORT > 0
    )


def send_reset_otp_email(to_email: str, otp_code: str) -> None:
    """Send a 6-digit password reset code over SMTP with TLS.

    Never logs the OTP code or SMTP credentials.
    """
    if not is_smtp_configured():
        raise RuntimeError("SMTP is not configured. Check SMTP_* values in .env.")

    message = EmailMessage()
    message["Subject"] = "Your TIKUVO Password Reset Code"
    message["From"] = config.SMTP_FROM.strip()
    message["To"] = to_email
    message.set_content(
        "Hello,\n\n"
        f"Your TIKUVO password reset code is: {otp_code}\n\n"
        f"This code expires in {config.OTP_EXPIRE_MINUTES} minutes and can only be used once.\n"
        "If you did not request a password reset, you can safely ignore this email.\n\n"
        "— TIKUVO · Intelligent Support, Made Simple.\n"
    )

    tls_context = ssl.create_default_context()
    with smtplib.SMTP(
        config.SMTP_HOST.strip(),
        config.SMTP_PORT,
        timeout=config.SMTP_TIMEOUT_SECONDS,
    ) as server:
        server.starttls(context=tls_context)
        if config.SMTP_USER.strip() and config.SMTP_PASSWORD:
            server.login(config.SMTP_USER.strip(), config.SMTP_PASSWORD)
        server.send_message(message)
