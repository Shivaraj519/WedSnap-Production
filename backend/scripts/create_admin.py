"""Create (or reset the password of) a WedSnap admin. Passwords are typed in the
terminal and never saved to a file.

    python scripts/create_admin.py
    python scripts/create_admin.py --reset
"""
import argparse
import getpass
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from app.core.security import check_password_policy, hash_password  # noqa: E402
from app.db.session import get_session_factory  # noqa: E402
from app.models.admin_user import AdminUser  # noqa: E402
from app.services.audit import record_audit  # noqa: E402

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def ask_password() -> str | None:
    password = getpass.getpass("Password (hidden): ")
    problem = check_password_policy(password)
    if problem:
        print(f"ERROR: {problem}")
        return None
    if getpass.getpass("Repeat password (hidden): ") != password:
        print("ERROR: the two passwords did not match.")
        return None
    return password


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="reset an existing admin's password")
    args = parser.parse_args()

    email = input("Admin email: ").strip().lower()
    if not EMAIL_PATTERN.match(email):
        print("ERROR: that does not look like an email address.")
        return 1

    display_name = "Admin"
    if not args.reset:
        display_name = input("Display name [Admin]: ").strip() or "Admin"

    password = ask_password()
    if password is None:
        return 1

    try:
        with get_session_factory()() as db:
            existing = db.execute(
                select(AdminUser).where(func.lower(AdminUser.email) == email)
            ).scalar_one_or_none()

            if args.reset:
                if existing is None:
                    print("ERROR: no admin with that email exists.")
                    return 1
                existing.password_hash = hash_password(password)
                record_audit(
                    db, actor_type="system", action="admin.password_reset",
                    entity_type="admin_user", entity_id=existing.id,
                )
                db.commit()
                print("Password updated.")
                return 0

            if existing is not None:
                print("ERROR: an admin with that email already exists. Use --reset to change the password.")
                return 1

            admin = AdminUser(
                email=email, password_hash=hash_password(password), display_name=display_name
            )
            db.add(admin)
            db.flush()
            record_audit(
                db, actor_type="system", action="admin.created",
                entity_type="admin_user", entity_id=admin.id,
            )
            db.commit()
            print(f"Admin created: {email}")
            return 0
    except SQLAlchemyError as exc:
        print(f"ERROR: database problem ({type(exc).__name__}). Run scripts/diagnose.py.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())