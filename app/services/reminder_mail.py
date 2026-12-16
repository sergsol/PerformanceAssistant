"""Build and send reminder mail. Bodies hold counts and links only, never goal or achievement
text, so stored content never reaches the mail provider."""

from __future__ import annotations

import calendar
import logging
import uuid
from datetime import UTC, date, datetime, time

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, func, select

from app.auth.mail import Mailer, Message
from app.auth.tokens import make_unsubscribe_token
from app.db.models import Achievement, GrowthGoal, ReminderLog, ReminderPrefs, User
from app.services import reminders as logic
from app.settings import Settings

logger = logging.getLogger("reminders")
BATCH = 500


def _period_label(cadence: str, today: date) -> str:
    if cadence == logic.QUARTERLY:
        return f"Q{(today.month - 1) // 3 + 1} {today.year}"
    return f"{calendar.month_name[today.month]} {today.year}"


def build_state(session: Session, prefs: ReminderPrefs, today: date) -> logic.UserState:
    uid = prefs.user_id
    start, end = logic.period_bounds(prefs.cadence, today)
    goals = session.exec(select(GrowthGoal).where(GrowthGoal.user_id == uid)).all()
    in_period = [g for g in goals if g.due_on and start <= g.due_on <= end]
    last_ach = session.exec(
        select(func.max(Achievement.occurred_on)).where(Achievement.user_id == uid)
    ).one()
    month_start = today.replace(day=1)
    ach_in_month = session.exec(
        select(func.count())
        .select_from(Achievement)
        .where(Achievement.user_id == uid, Achievement.occurred_on >= month_start)
        .where(Achievement.occurred_on <= today)
    ).one()
    logs = session.exec(select(ReminderLog).where(ReminderLog.user_id == uid)).all()
    last_sent = max((_aware(entry.sent_at) for entry in logs), default=None)
    return logic.UserState(
        cadence=prefs.cadence,
        goals_due_in_period=len(in_period),
        open_goals_due_in_period=sum(g.status == "open" for g in in_period),
        open_goals_total=sum(g.status == "open" for g in goals),
        achievements_in_month=ach_in_month,
        last_achievement_on=last_ach,
        last_sent_at=last_sent,
        review_months=tuple(prefs.review_months) if prefs.review_months else None,
        already_sent={(entry.kind, entry.period_key) for entry in logs},
    )


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def build_message(
    settings: Settings,
    user: User,
    prefs: ReminderPrefs,
    state: logic.UserState,
    due: logic.Due,
    today: date,
) -> Message:
    app_url = f"{settings.frontend_url.rstrip('/')}/growth"
    token = make_unsubscribe_token(user.id)
    unsub_page = f"{settings.frontend_url.rstrip('/')}/reminders/unsubscribe#t={token}"
    unsub_api = f"{settings.api_public_url.rstrip('/')}/api/reminders/unsubscribe?t={token}"
    label = _period_label(prefs.cadence, today)

    if due.kind == logic.REVIEW:
        if prefs.review_months:
            next_month = calendar.month_name[today.month % 12 + 1]
            subject = f"Review season is coming in {next_month}"
            lines = [f"Performance reviews at your company happen around {next_month}."]
        else:
            subject = "Review season is here: prepare your evidence"
            lines = [
                "Performance reviews often happen in the first quarter of the year.",
                "We assumed this because you did not set your review months. If your company "
                "reviews at other times, change them in the app.",
            ]
        lines.append(
            "Now is the time to log what you achieved and run your self-assessment, "
            "so the evidence is fresh."
        )
    elif due.kind == logic.PLAN:
        subject = f"Set your goals for {label}"
        lines = [
            f"A new period has started ({label}). Pick one to three goals to move you "
            "toward your target level.",
        ]
    elif due.kind == logic.CHECKIN:
        n = state.open_goals_due_in_period
        subject = f"{calendar.month_name[today.month]} is ending: check in on your goals"
        lines = [
            f"You have {n} goal(s) still open for {label}."
            if n
            else f"Your goals for {label} are done.",
            "Take two minutes to mark what you completed and log what you did this month, "
            "while you still remember it. It is far easier than rebuilding it at the end of "
            "the quarter.",
        ]
    else:
        n = state.open_goals_total
        subject = f"{n} open goal(s) are waiting"
        lines = [
            f"You have {n} open goal(s) and no achievement logged for a while.",
            "A short entry about what you did and what it changed keeps your progress visible.",
        ]
    body = "\n\n".join(lines) + f"\n\nOpen your growth plan: {app_url}\n"
    body += (
        "\n--\nYou get this because you turned on reminders. "
        f"Turn them off: {unsub_page}\nQuestions: privacy@performcompass.com\n"
    )
    return Message(
        to=user.email,
        subject=subject,
        text=body,
        headers={
            "List-Unsubscribe": f"<{unsub_api}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        },
    )


def run_due(
    session: Session, mailer: Mailer, settings: Settings, today: date, after: uuid.UUID | None
) -> dict:
    """Send what is due for up to BATCH opted-in paid users after `after`.

    A send is recorded before the mail leaves and rolled back if the mailer fails, so a failed
    send is retried on the next run and a repeated run never mails twice."""
    q = (
        select(ReminderPrefs, User)
        .join(User, User.id == ReminderPrefs.user_id)
        .where(ReminderPrefs.unsubscribed_at.is_(None), User.plan == "paid")
        .order_by(ReminderPrefs.user_id)
        .limit(BATCH)
    )
    if after is not None:
        q = q.where(ReminderPrefs.user_id > after)
    rows = session.exec(q).all()
    sent = failed = 0
    for prefs, user in rows:
        state = build_state(session, prefs, today)
        due = logic.due_reminder(state, today)
        if due is None:
            continue
        entry = ReminderLog(
            user_id=user.id,
            kind=due.kind,
            period_key=due.period_key,
            sent_at=datetime.combine(today, time(7), tzinfo=UTC),  # the run's day, not wall clock
        )
        session.add(entry)
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            continue
        try:
            mailer.send(build_message(settings, user, prefs, state, due, today))
        except Exception:
            logger.warning("reminder mail failed", extra={"kind": due.kind})
            session.rollback()
            failed += 1
            continue
        session.commit()
        sent += 1
    next_after = rows[-1][0].user_id if len(rows) == BATCH else None
    return {
        "processed": len(rows),
        "sent": sent,
        "failed": failed,
        "next_after": str(next_after) if next_after else None,
    }


__all__ = ["BATCH", "build_message", "build_state", "run_due"]
