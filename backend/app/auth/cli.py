"""Admin accounts from the terminal: the first admin, or a way back in if every admin is locked out.

    cd backend
    uv run python -m app.auth.cli create-admin you@example.com "Your name"
    uv run python -m app.auth.cli reset-password you@example.com
    uv run python -m app.auth.cli unlock          # turns the kill switch off
    uv run python -m app.auth.cli list

Passwords are typed at a hidden prompt, never passed on the command line.
"""
from __future__ import annotations

import argparse
import getpass
import sys

from app.auth import core
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import AuthUser


def _password() -> str:
    while True:
        first = getpass.getpass("New password: ")
        problem = core.password_problem(first)
        if problem:
            print(problem)
            continue
        if getpass.getpass("Again: ") != first:
            print("They don't match.")
            continue
        return first


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m app.auth.cli")
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create-admin")
    c.add_argument("email")
    c.add_argument("name", nargs="?", default=None)
    r = sub.add_parser("reset-password")
    r.add_argument("email")
    sub.add_parser("unlock")
    sub.add_parser("list")
    args = ap.parse_args()

    db = get_db()
    try:
        if args.command == "list":
            for u in db.query(AuthUser).order_by(AuthUser.id):
                print(f"{u.id:>4}  {u.email:<40} {u.role:<7} {u.status:<9} ai={'on' if u.can_use_ai else 'off'}")
            return
        if args.command == "unlock":
            core.set_switch(db, "lockdown", False, None)
            core.record(db, "lockdown_off", detail_source="cli")
            print("The app is unlocked.")
            return
        email = args.email.strip().lower()
        user = db.query(AuthUser).filter(AuthUser.email == email).first()
        if args.command == "create-admin":
            password = _password()
            t = core.now()
            if user is None:
                user = AuthUser(email=email, name=args.name, signup_method="admin", created_at=t)
                db.add(user)
            user.password_hash, user.role, user.status, user.can_use_ai = core.hash_password(password), "admin", "active", True
            user.must_change_password, user.approved_at = False, user.approved_at or t
            db.commit()
            core.record(db, "admin_created", user_id=user.id, email=email, detail_source="cli")
            print(f"{email} is an admin. Sign in at the app.")
        elif args.command == "reset-password":
            if user is None:
                sys.exit(f"No account for {email}")
            user.password_hash, user.must_change_password = core.hash_password(_password()), False
            db.commit()
            core.end_sessions(db, user.id)
            core.record(db, "password_reset", user_id=user.id, email=email, detail_source="cli")
            print(f"Password changed for {email}; their other sessions are signed out.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
