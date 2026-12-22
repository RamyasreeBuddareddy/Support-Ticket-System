"""Authentication endpoints: register, login, logout, profile, and password reset."""

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models.password_reset import PasswordResetOTP
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
    UserRole,
)
from app.services.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.services.email_service import is_smtp_configured, send_reset_otp_email
from app.services.password_reset import (
    ensure_utc,
    generate_otp_code,
    hash_otp_code,
    is_rate_limited,
    otp_expiry_from,
    verify_otp_hash,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])

GENERIC_RESET_MESSAGE = (
    "If an account with that email exists, a 6-digit reset code has been sent."
)
INVALID_OTP_MESSAGE = "Invalid or expired reset code."


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create a standard `user` account and return a JWT so the user is logged in."""
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # Always force role='user' on self-registration (admins are created via scripts/create_admin.py).
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=UserRole.USER.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Verify email and password, returning a signed, expiring JWT."""
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        # Generic error avoids revealing whether the email exists.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Invalidate the caller's existing JWTs by bumping `token_version`."""
    current_user.token_version += 1
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    """Return the currently authenticated user's profile."""
    return current_user


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Generate a hashed 6-digit OTP and email it over SMTP TLS.

    Returns the exact same message whether or not the email is registered.
    Never logs OTP codes or passwords.
    """
    if not is_smtp_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email is not configured on the server.",
        )

    # Rate limit BEFORE checking the DB so registered and unknown emails behave identically.
    if is_rate_limited(payload.email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many reset requests. Please wait before trying again.",
        )

    user = db.query(User).filter(User.email == payload.email).first()
    if user is None:
        return MessageResponse(message=GENERIC_RESET_MESSAGE)

    now = datetime.now(timezone.utc)

    # Invalidate any earlier unused OTPs so only the latest code works.
    db.query(PasswordResetOTP).filter(
        PasswordResetOTP.user_id == user.id,
        PasswordResetOTP.used_at.is_(None),
    ).update({PasswordResetOTP.used_at: now})

    otp_code = generate_otp_code()
    otp_record = PasswordResetOTP(
        user_id=user.id,
        code_hash=hash_otp_code(user.id, otp_code),
        attempts=0,
        expires_at=otp_expiry_from(now),
        used_at=None,
        created_at=now,
    )
    db.add(otp_record)
    db.commit()

    try:
        send_reset_otp_email(user.email, otp_code)
    except Exception as exc:
        # Log ONLY the error class name — never the code, password, or SMTP secrets.
        logger.error("Failed to send password reset email (%s).", type(exc).__name__)
        # Still return the generic 200 message so email existence cannot be enumerated.

    return MessageResponse(message=GENERIC_RESET_MESSAGE)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Verify the latest 6-digit OTP, update the password, and invalidate old JWTs."""
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_OTP_MESSAGE,
        )

    otp_record = (
        db.query(PasswordResetOTP)
        .filter(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.used_at.is_(None),
        )
        .order_by(PasswordResetOTP.created_at.desc(), PasswordResetOTP.id.desc())
        .first()
    )
    if otp_record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_OTP_MESSAGE,
        )

    now = datetime.now(timezone.utc)

    # Enforce 10-minute expiration and 5-attempt limit.
    if ensure_utc(otp_record.expires_at) <= now:
        otp_record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_OTP_MESSAGE,
        )

    if otp_record.attempts >= config.OTP_MAX_ATTEMPTS:
        otp_record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_OTP_MESSAGE,
        )

    if not verify_otp_hash(user.id, payload.otp, otp_record.code_hash):
        otp_record.attempts += 1
        if otp_record.attempts >= config.OTP_MAX_ATTEMPTS:
            otp_record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_OTP_MESSAGE,
        )

    # Valid code: update password, mark OTP used (one-time), and invalidate old JWTs.
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    otp_record.used_at = now
    db.commit()

    return MessageResponse(message="Password updated successfully. Please log in with your new password.")
