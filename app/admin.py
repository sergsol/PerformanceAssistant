"""Owner-only maintenance commands. Run on the server with DATABASE_URL set:

python -m app.admin set-plan someone@example.com paid
python -m app.admin dump someone@example.com     # data-access request (JSON on stdout)
python -m app.admin erase someone@example.com    # erasure request
"""

from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import delete
from sqlmodel import Session, select

from app.db.models import (
    Achievement,
    Assessment,
    CompanyProfile,
    GrowthGoal,
    Identity,
    MagicLink,
    RefreshToken,
    ReminderLog,
    ReminderPrefs,
    User,
    UserPrefs,
    normalize_email,
)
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


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def dump_user(session: Session, email: str) -> dict | None:
    """Everything stored about one person (data-access request); no token hashes."""
    email = normalize_email(email)
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None:
        return None
    identities = session.exec(select(Identity).where(Identity.user_id == user.id)).all()
    sessions = session.exec(select(RefreshToken).where(RefreshToken.user_id == user.id)).all()
    links = session.exec(select(MagicLink).where(MagicLink.email == email)).all()
    saved = session.exec(
        select(Assessment).where(Assessment.user_id == user.id).order_by(Assessment.created_at)
    ).all()
    profile = session.get(CompanyProfile, user.id)
    prefs = session.get(UserPrefs, user.id)
    reminder_prefs = session.get(ReminderPrefs, user.id)
    entries = session.exec(
        select(Achievement).where(Achievement.user_id == user.id).order_by(Achievement.occurred_on)
    ).all()
    return {
        "growth": {
            "target_role": prefs.target_role if prefs else None,
            "goals": [
                {
                    "dimension": g.dimension,
                    "text": g.text,
                    "status": g.status,
                    "period": g.period,
                    "due_on": _iso(g.due_on),
                }
                for g in session.exec(select(GrowthGoal).where(GrowthGoal.user_id == user.id)).all()
            ],
        },
        "achievements_consent_at": _iso(prefs.achievements_consent_at) if prefs else None,
        "achievements": [
            {
                "occurred_on": a.occurred_on.isoformat(),
                "text": a.text,
                "dimension": a.dimension,
                "impact_what": a.impact_what,
                "impact_before": a.impact_before,
                "impact_after": a.impact_after,
            }
            for a in entries
        ],
        "reminders": {
            "settings": None
            if reminder_prefs is None
            else {
                "cadence": reminder_prefs.cadence,
                "review_months": reminder_prefs.review_months,
                "consent_at": _iso(reminder_prefs.consent_at),
                "unsubscribed_at": _iso(reminder_prefs.unsubscribed_at),
            },
            "sent": [
                {"kind": r.kind, "period_key": r.period_key, "sent_at": _iso(r.sent_at)}
                for r in session.exec(
                    select(ReminderLog).where(ReminderLog.user_id == user.id)
                ).all()
            ],
        },
        "company_profile": None
        if profile is None
        else {
            k: getattr(profile, k)
            for k in ("size_band", "stage", "team_structure", "evaluation", "description")
        },
        "account": {
            "email": user.email,
            "plan": user.plan,
            "terms_version": user.terms_version,
            "created_at": _iso(user.created_at),
            "last_login_at": _iso(user.last_login_at),
        },
        "sign_in_methods": [i.provider for i in identities],
        "sessions": [
            {
                "created_at": _iso(t.created_at),
                "expires_at": _iso(t.expires_at),
                "revoked_at": _iso(t.revoked_at),
            }
            for t in sessions
        ],
        "sign_in_links": [
            {"expires_at": _iso(m.expires_at), "used_at": _iso(m.used_at)} for m in links
        ],
        "saved_assessments": [
            {
                "id": str(a.id),
                "created_at": _iso(a.created_at),
                "scorecard_role": a.scorecard_role,
                "overall_band": a.overall_band,
                "label": a.label,
                "source": a.source,
                "result": a.result,
            }
            for a in saved
        ],
    }


def erase_user(session: Session, email: str) -> bool:
    """Delete the account and everything linked to it, including sign-in links by email."""
    email = normalize_email(email)
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None:
        return False
    # Explicit deletes: SQLite does not enforce cascades by default.
    for model in (
        Assessment,
        Achievement,
        GrowthGoal,
        UserPrefs,
        ReminderLog,
        ReminderPrefs,
        CompanyProfile,
        RefreshToken,
        Identity,
    ):
        session.exec(delete(model).where(model.user_id == user.id))
    session.exec(delete(MagicLink).where(MagicLink.email == email))
    session.exec(delete(User).where(User.id == user.id))
    session.commit()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.admin")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("set-plan", help="set an account's plan")
    p.add_argument("email")
    p.add_argument("plan", choices=PLANS)
    for name, text in (
        ("dump", "print all data held about an account as JSON"),
        ("erase", "delete an account and all its data"),
    ):
        sub.add_parser(name, help=text).add_argument("email")
    args = parser.parse_args(argv)
    with Session(engine) as session:
        if args.cmd == "set-plan":
            if not set_plan(session, args.email, args.plan):
                print("No account with that email.", file=sys.stderr)
                return 1
            print(f"Plan for {normalize_email(args.email)} is now {args.plan}.")
        elif args.cmd == "dump":
            data = dump_user(session, args.email)
            if data is None:
                print("No account with that email.", file=sys.stderr)
                return 1
            print(json.dumps(data, indent=2, ensure_ascii=False))
        elif args.cmd == "erase":
            if not erase_user(session, args.email):
                print("No account with that email.", file=sys.stderr)
                return 1
            print(f"Erased {normalize_email(args.email)} and all linked data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
