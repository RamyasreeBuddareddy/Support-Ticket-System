"""CLI script to create the first admin account safely (no hard-coded passwords).

Usage:
    python scripts/create_admin.py
"""

import getpass
import re
import sys
from pathlib import Path

# Allow importing `app` when running this script directly.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import SessionLocal, engine, migrate_database  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.auth import UserRole  # noqa: E402
from app.services.auth import hash_password  # noqa: E402

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def main() -> None:
    # Ensure the users table and migrations exist before inserting an admin.
    migrate_database(engine)

    email = input("Admin email: ").strip().lower()
    if not email or not EMAIL_PATTERN.match(email):
        print("Error: Please enter a valid email address.")
        sys.exit(1)

    password = getpass.getpass("Admin password (min 8 chars, input hidden): ")
    if len(password) < 8 or not password.strip():
        print("Error: Password must be at least 8 non-blank characters.")
        sys.exit(1)

    confirm = getpass.getpass("Confirm admin password: ")
    if password != confirm:
        print("Error: Passwords do not match.")
        sys.exit(1)

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing is not None:
            print(f"Error: A user with email '{email}' already exists (role={existing.role}).")
            sys.exit(1)

        admin = User(
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
        )
        db.add(admin)
        db.commit()
        print(f"Admin account created successfully for '{email}'.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
