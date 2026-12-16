"""Owner-only maintenance commands. Run on the server with DATABASE_URL set:

python -m app.admin set-plan someone@example.com paid
"""

from __future__ import annotations

import argparse
import sys

from sqlmodel import Session, select

from app.db.models import User, normalize_email
from app.db.session import engine

PLANS = ("free", "paid")


def set_plan(session: Session, email: str, plan: str) -> bool:
    user = session.exec(select(User).where(User.email == normalize_email(email))).first()
    if user is None:
        return False
    user.plan = plan
    session.add(user)
    session.commit()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.admin")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("set-plan", help="set an account's plan")
    p.add_argument("email")
    p.add_argument("plan", choices=PLANS)
    args = parser.parse_args(argv)
    with Session(engine) as session:
        if args.cmd == "set-plan":
            if not set_plan(session, args.email, args.plan):
                print("No account with that email.", file=sys.stderr)
                return 1
            print(f"Plan for {normalize_email(args.email)} is now {args.plan}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
