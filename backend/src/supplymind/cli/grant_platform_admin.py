"""Operator tool: grant or revoke platform-admin flag on an existing user.

Usage (from backend/ with .env loaded):

  uv run python -m supplymind.cli.grant_platform_admin user@example.com
  uv run python -m supplymind.cli.grant_platform_admin user@example.com --revoke

Does not create accounts. Never prints passwords or session tokens.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from supplymind.config import get_settings
from supplymind.db.session import make_engine, make_session_factory
from supplymind.modules.identity.models import User


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Grant or revoke platform administrator flag.")
    parser.add_argument("email", help="Existing account email")
    parser.add_argument(
        "--revoke",
        action="store_true",
        help="Remove platform-admin privilege instead of granting it",
    )
    args = parser.parse_args(argv)
    email = args.email.strip().lower()
    settings = get_settings()
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    session = factory()
    try:
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            # Case-insensitive lookup matching unique index
            user = session.scalar(select(User).where(User.email.ilike(email)))
        if user is None:
            print("error: user not found", file=sys.stderr)
            return 1
        user.is_platform_admin = not args.revoke
        session.commit()
        state = "revoked" if args.revoke else "granted"
        print(f"platform_admin {state} for {user.email}")
        return 0
    except Exception as exc:
        session.rollback()
        print(f"error: {type(exc).__name__}", file=sys.stderr)
        return 1
    finally:
        session.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
