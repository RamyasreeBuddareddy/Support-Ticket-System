"""Shared pytest fixtures using an isolated in-memory SQLite database and JWT auth helpers."""

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import config
from app.database import Base, enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.user import User
from app.schemas.auth import UserRole
from app.services.auth import create_access_token, hash_password
from app.services.password_reset import clear_rate_limits


def _make_auth_header(user: User) -> dict[str, str]:
    token = create_access_token(user)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def test_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide a test-only JWT signing secret without touching .env."""
    monkeypatch.setattr(config, "JWT_SECRET_KEY", "pytest-only-secret-key-not-for-production-12345")
    monkeypatch.setattr(config, "JWT_EXPIRE_MINUTES", 60)
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.test.local")
    monkeypatch.setattr(config, "SMTP_PORT", 587)
    monkeypatch.setattr(config, "SMTP_USER", "sender@test.local")
    monkeypatch.setattr(config, "SMTP_PASSWORD", "super-secret-smtp-pass")
    monkeypatch.setattr(config, "SMTP_FROM", "noreply@test.local")
    clear_rate_limits()


@pytest.fixture()
def test_db_factory() -> Generator[sessionmaker[Session], None, None]:
    """Create a fresh in-memory SQLite database (with foreign keys enabled) per test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(test_engine, "connect", enable_sqlite_foreign_keys)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def db_session(test_db_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    db = test_db_factory()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(test_db_factory: sessionmaker[Session]) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated in-memory SQLite DB."""

    def override_get_db() -> Generator[Session, None, None]:
        db = test_db_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _create_user(db: Session, email: str, password: str, role: UserRole) -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        role=role.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    return _create_user(db_session, "admin@example.com", "AdminPass123!", UserRole.ADMIN)


@pytest.fixture()
def regular_user(db_session: Session) -> User:
    return _create_user(db_session, "alice@example.com", "AlicePass123!", UserRole.USER)


@pytest.fixture()
def other_user(db_session: Session) -> User:
    return _create_user(db_session, "bob@example.com", "BobPass123!", UserRole.USER)


@pytest.fixture()
def admin_headers(admin_user: User) -> dict[str, str]:
    return _make_auth_header(admin_user)


@pytest.fixture()
def user_headers(regular_user: User) -> dict[str, str]:
    return _make_auth_header(regular_user)


@pytest.fixture()
def other_user_headers(other_user: User) -> dict[str, str]:
    return _make_auth_header(other_user)
