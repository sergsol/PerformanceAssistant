"""When to send a goal reminder. Pure date logic: no database, no mail, no clock.

A reminder is one of three kinds, decided from a small snapshot of the user's state:
plan (a new period began and there are no goals for it), checkin (the period is about to end)
and nudge (open goals but no recent achievement). The caller records every send in
`reminder_log`, so the same (kind, period_key) is never sent twice.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

PLAN, CHECKIN, NUDGE, REVIEW = "plan", "checkin", "nudge", "review"
MONTHLY, QUARTERLY = "monthly", "quarterly"

# When the user does not know their company's review cycle we assume reviews happen in the first
# quarter, after the year ends (owner's judgement, not measured data). One heads-up then goes out
# in early January. A user who enters their own months gets a heads-up the month before each one.
DEFAULT_REVIEW_HEADS_UP_MONTHS = (1,)
REVIEW_WINDOW_DAYS = 3  # sent in the first 3 days of the month before a review month

PLAN_WINDOW_DAYS = 3  # a missed run on day 1 is still caught on days 2 and 3
CHECKIN_WINDOW_DAYS = 3  # sent in the last 3 days of every month
MIN_GAP_DAYS = 3  # no two mails closer than this
NUDGE_GAP_DAYS = 14  # a nudge needs this long without any mail
STALE_ACHIEVEMENT_DAYS = 30


def period_bounds(cadence: str, today: date) -> tuple[date, date]:
    """First and last day of the month or quarter containing `today`."""
    if cadence == QUARTERLY:
        first_month = 3 * ((today.month - 1) // 3) + 1
        last_month = first_month + 2
    else:
        first_month = last_month = today.month
    start = date(today.year, first_month, 1)
    end = date(today.year, last_month, calendar.monthrange(today.year, last_month)[1])
    return start, end


def period_key(cadence: str, today: date) -> str:
    if cadence == QUARTERLY:
        return f"{today.year}-Q{(today.month - 1) // 3 + 1}"
    return f"{today.year}-{today.month:02d}"


@dataclass
class UserState:
    """Everything the decision needs; built from the database by the caller."""

    cadence: str
    goals_due_in_period: int = 0  # any status, due_on inside the current period
    open_goals_due_in_period: int = 0
    open_goals_total: int = 0  # includes goals with no period
    achievements_in_month: int = 0  # check-ins are monthly even for quarterly goals
    last_achievement_on: date | None = None
    last_sent_at: datetime | None = None  # any kind
    review_months: tuple[int, ...] | None = None  # None = use DEFAULT_REVIEW_MONTHS
    already_sent: set[tuple[str, str]] = field(default_factory=set)  # (kind, period_key)


@dataclass(frozen=True)
class Due:
    kind: str
    period_key: str


def due_reminder(state: UserState, today: date) -> Due | None:
    """The one reminder to send today, or None. Priority: review, plan, check-in, nudge."""
    if state.last_sent_at is not None:
        since = (today - state.last_sent_at.date()).days
        if since < MIN_GAP_DAYS:
            return None
    else:
        since = None

    start, _ = period_bounds(state.cadence, today)
    key = period_key(state.cadence, today)

    # Review season is next month: time to collect achievements and run the self-assessment.
    if state.review_months:
        heads_up_months = tuple((m - 2) % 12 + 1 for m in state.review_months)  # month before
    else:
        heads_up_months = DEFAULT_REVIEW_HEADS_UP_MONTHS
    review_key = f"{today.year}-{today.month:02d}-review"
    if (
        today.day <= REVIEW_WINDOW_DAYS
        and today.month in heads_up_months
        and (REVIEW, review_key) not in state.already_sent
    ):
        return Due(REVIEW, review_key)

    if (
        (today - start).days < PLAN_WINDOW_DAYS
        and state.goals_due_in_period == 0
        and (PLAN, key) not in state.already_sent
    ):
        return Due(PLAN, key)

    # Check-in is monthly for everyone, so a quarterly user logs progress as it happens instead of
    # reconstructing the whole quarter at its end.
    month_end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    month_key = f"{today.year}-{today.month:02d}"
    if (
        (month_end - today).days < CHECKIN_WINDOW_DAYS
        and (state.open_goals_due_in_period > 0 or state.achievements_in_month == 0)
        and (CHECKIN, month_key) not in state.already_sent
    ):
        return Due(CHECKIN, month_key)

    stale = state.last_achievement_on is None or (today - state.last_achievement_on) > timedelta(
        days=STALE_ACHIEVEMENT_DAYS
    )
    if (
        state.open_goals_total > 0
        and stale
        and (since is None or since >= NUDGE_GAP_DAYS)
        and (NUDGE, today.isoformat()) not in state.already_sent
    ):
        return Due(NUDGE, today.isoformat())

    return None
