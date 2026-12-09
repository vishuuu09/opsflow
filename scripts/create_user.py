"""Create an OpsFlow user without exposing passwords in shell history."""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an OpsFlow user account.")
    parser.add_argument("--username", required=True, help="Login username")
    parser.add_argument(
        "--role",
        choices=("viewer", "operator", "admin"),
        default="viewer",
        help="Account role (default: viewer)",
    )
    args = parser.parse_args()
    username = args.username.strip().lower()
    if not username or len(username) > 80:
        parser.error("username must contain between 1 and 80 characters")

    password = getpass.getpass("Password (minimum 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        parser.error("passwords do not match")

    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        parser.error(str(exc))

    with SessionLocal() as db:
        existing = db.execute(
            select(User).where(User.username == username)
        ).scalar_one_or_none()
        if existing is not None:
            parser.error(f"user {username!r} already exists")

        db.add(User(username=username, password_hash=password_hash, role=args.role))
        db.commit()

    print(f"Created {args.role} account {username!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
