"""Tests for Forgot Password / Reset Password using hashed email OTP over mocked SMTP."""

from datetime import datetime, timedelta, timezone
import logging
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import config
from app.models.password_reset import PasswordResetOTP
from app.models.user import User
from app.services.email_service import send_reset_otp_email
from app.services.password_reset import is_rate_limited


def test_forgot_and_reset_password_full_flow_invalidates_old_jwt(
    client: TestClient,
    db_session: Session,
    regular_user: User,
    user_headers: dict[str, str],
) -> None:
    sent_payloads: list[tuple[str, str]] = []

    def fake_send(to_email: str, otp_code: str) -> None:
        sent_payloads.append((to_email, otp_code))

    # Existing JWT works before reset.
    assert client.get("/auth/me", headers=user_headers).status_code == 200

    with patch("app.routes.auth.send_reset_otp_email", side_effect=fake_send):
        resp = client.post("/auth/forgot-password", json={"email": regular_user.email})

    assert resp.status_code == 200
    assert len(sent_payloads) == 1
    recipient, otp_code = sent_payloads[0]
    assert recipient == regular_user.email
    assert len(otp_code) == 6 and otp_code.isdigit()

    # Only a HASH is stored in the database — never the raw 6-digit code.
    otp_row = db_session.query(PasswordResetOTP).filter(PasswordResetOTP.user_id == regular_user.id).one()
    assert otp_row.code_hash != otp_code
    assert otp_code not in otp_row.code_hash
    assert len(otp_row.code_hash) == 64

    # Reset password using the emailed code.
    reset = client.post(
        "/auth/reset-password",
        json={
            "email": regular_user.email,
            "otp": otp_code,
            "new_password": "BrandNewPassword123!",
        },
    )
    assert reset.status_code == 200

    # Old JWT is immediately invalidated.
    assert client.get("/auth/me", headers=user_headers).status_code == 401

    # Old password no longer works; new password works.
    assert (
        client.post(
            "/auth/login",
            json={"email": regular_user.email, "password": "AlicePass123!"},
        ).status_code
        == 401
    )
    new_login = client.post(
        "/auth/login",
        json={"email": regular_user.email, "password": "BrandNewPassword123!"},
    )
    assert new_login.status_code == 200

    # Same OTP cannot be reused (single-use enforcement).
    reuse = client.post(
        "/auth/reset-password",
        json={
            "email": regular_user.email,
            "otp": otp_code,
            "new_password": "AnotherPassword123!",
        },
    )
    assert reuse.status_code == 400


def test_same_response_for_registered_and_unknown_email(
    client: TestClient,
    regular_user: User,
) -> None:
    with patch("app.routes.auth.send_reset_otp_email") as mock_send:
        known = client.post("/auth/forgot-password", json={"email": regular_user.email})
        unknown = client.post("/auth/forgot-password", json={"email": "nobody@example.com"})

    assert known.status_code == 200
    assert unknown.status_code == 200
    assert known.json() == unknown.json()
    # SMTP is called only for the real user.
    assert mock_send.call_count == 1
    assert mock_send.call_args.args[0] == regular_user.email


def test_otp_expires_after_10_minutes(
    client: TestClient,
    db_session: Session,
    regular_user: User,
) -> None:
    captured: list[str] = []
    with patch("app.routes.auth.send_reset_otp_email", side_effect=lambda _e, c: captured.append(c)):
        client.post("/auth/forgot-password", json={"email": regular_user.email})

    otp_row = db_session.query(PasswordResetOTP).filter(PasswordResetOTP.user_id == regular_user.id).one()
    otp_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()

    resp = client.post(
        "/auth/reset-password",
        json={"email": regular_user.email, "otp": captured[0], "new_password": "NewPassword123!"},
    )
    assert resp.status_code == 400


def test_otp_locks_out_after_5_wrong_attempts(
    client: TestClient,
    db_session: Session,
    regular_user: User,
) -> None:
    captured: list[str] = []
    with patch("app.routes.auth.send_reset_otp_email", side_effect=lambda _e, c: captured.append(c)):
        client.post("/auth/forgot-password", json={"email": regular_user.email})

    real_code = captured[0]
    wrong_code = "000000" if real_code != "000000" else "999999"

    for _ in range(config.OTP_MAX_ATTEMPTS):
        attempt = client.post(
            "/auth/reset-password",
            json={"email": regular_user.email, "otp": wrong_code, "new_password": "NewPassword123!"},
        )
        assert attempt.status_code == 400

    # Even the real code must fail after 5 wrong attempts.
    sixth = client.post(
        "/auth/reset-password",
        json={"email": regular_user.email, "otp": real_code, "new_password": "NewPassword123!"},
    )
    assert sixth.status_code == 400


def test_rate_limiting_same_for_known_and_unknown_emails(
    client: TestClient,
    regular_user: User,
) -> None:
    with patch("app.routes.auth.send_reset_otp_email"):
        # Cooldown (60s): immediate second request returns 429 for both emails.
        assert client.post("/auth/forgot-password", json={"email": regular_user.email}).status_code == 200
        known_second = client.post("/auth/forgot-password", json={"email": regular_user.email})
        assert known_second.status_code == 429

        assert client.post("/auth/forgot-password", json={"email": "ghost@example.com"}).status_code == 200
        unknown_second = client.post("/auth/forgot-password", json={"email": "ghost@example.com"})
        assert unknown_second.status_code == 429
        assert known_second.json() == unknown_second.json()

    # Hourly cap: 5 allowed when spaced > 60s apart, 6th blocked.
    base = 1_700_000_000.0
    for i in range(config.OTP_MAX_REQUESTS_PER_HOUR):
        assert is_rate_limited("hourly@example.com", now_ts=base + (i * 120)) is False
    assert is_rate_limited("hourly@example.com", now_ts=base + (6 * 120)) is True


def test_smtp_failure_returns_generic_message_and_never_logs_secrets(
    client: TestClient,
    regular_user: User,
    caplog,
) -> None:
    captured_code: list[str] = []

    def failing_send(_to: str, otp_code: str) -> None:
        captured_code.append(otp_code)
        raise RuntimeError("SMTP connection refused")

    with caplog.at_level(logging.ERROR):
        with patch("app.routes.auth.send_reset_otp_email", side_effect=failing_send):
            resp = client.post("/auth/forgot-password", json={"email": regular_user.email})

    assert resp.status_code == 200
    assert "if an account" in resp.json()["message"].lower()
    assert len(captured_code) == 1
    assert captured_code[0] not in caplog.text
    assert config.SMTP_PASSWORD not in caplog.text


def test_unconfigured_smtp_returns_503(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(config, "SMTP_HOST", "")
    resp = client.post("/auth/forgot-password", json={"email": "anyone@example.com"})
    assert resp.status_code == 503


def test_reset_validation_errors(client: TestClient, regular_user: User) -> None:
    assert (
        client.post(
            "/auth/reset-password",
            json={"email": regular_user.email, "otp": "12ab56", "new_password": "ValidPassword1!"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/auth/reset-password",
            json={"email": regular_user.email, "otp": "123456", "new_password": "short"},
        ).status_code
        == 422
    )


def test_send_reset_otp_email_uses_smtp_tls() -> None:
    fake_server = MagicMock()
    mock_smtp_ctx = MagicMock()
    mock_smtp_ctx.__enter__.return_value = fake_server

    with patch("app.services.email_service.smtplib.SMTP", return_value=mock_smtp_ctx) as mock_smtp:
        send_reset_otp_email("alice@example.com", "123456")

    mock_smtp.assert_called_once_with(
        config.SMTP_HOST,
        config.SMTP_PORT,
        timeout=config.SMTP_TIMEOUT_SECONDS,
    )
    fake_server.starttls.assert_called_once()
    fake_server.login.assert_called_once_with(config.SMTP_USER, config.SMTP_PASSWORD)
    fake_server.send_message.assert_called_once()
    sent_msg = fake_server.send_message.call_args.args[0]
    assert sent_msg["To"] == "alice@example.com"
    assert sent_msg["From"] == config.SMTP_FROM
    assert "123456" in sent_msg.get_content()


def test_frontend_includes_forgot_password_screen(client: TestClient) -> None:
    html = client.get("/").text
    assert "forgot-password-link" in html
    assert "forgot-form" in html
    assert "reset-form" in html
    assert "reset-otp" in html
