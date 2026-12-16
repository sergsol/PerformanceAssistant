from datetime import date, datetime

import pytest

from app.services.reminders import (
    CHECKIN,
    NUDGE,
    PLAN,
    REVIEW,
    Due,
    UserState,
    due_reminder,
    period_bounds,
    period_key,
)


@pytest.mark.parametrize(
    ("cadence", "today", "start", "end"),
    [
        ("monthly", date(2026, 12, 16), date(2026, 12, 1), date(2026, 12, 31)),
        ("monthly", date(2028, 2, 10), date(2028, 2, 1), date(2028, 2, 29)),  # leap year
        ("monthly", date(2027, 2, 10), date(2027, 2, 1), date(2027, 2, 28)),
        ("quarterly", date(2026, 12, 16), date(2026, 10, 1), date(2026, 12, 31)),
        ("quarterly", date(2027, 1, 1), date(2027, 1, 1), date(2027, 3, 31)),
        ("quarterly", date(2026, 6, 30), date(2026, 4, 1), date(2026, 6, 30)),
    ],
)
def test_period_bounds(cadence, today, start, end):
    assert period_bounds(cadence, today) == (start, end)


def test_period_keys():
    assert period_key("monthly", date(2026, 3, 9)) == "2026-03"
    assert period_key("quarterly", date(2026, 3, 9)) == "2026-Q1"
    assert period_key("quarterly", date(2026, 10, 1)) == "2026-Q4"


def test_plan_on_first_day_without_goals():
    s = UserState(cadence="monthly")
    assert due_reminder(s, date(2027, 4, 1)) == Due(PLAN, "2027-04")


def test_plan_window_catches_a_missed_run_but_not_later():
    s = UserState(cadence="monthly")
    assert due_reminder(s, date(2027, 4, 3)) == Due(PLAN, "2027-04")
    assert due_reminder(s, date(2027, 4, 4)) is None


def test_no_plan_when_goals_exist_for_the_period():
    s = UserState(cadence="monthly", goals_due_in_period=1, open_goals_due_in_period=1)
    assert due_reminder(s, date(2027, 4, 1)) is None


def test_quarterly_user_gets_no_plan_mid_quarter_start_of_month():
    s = UserState(cadence="quarterly")
    assert due_reminder(s, date(2027, 2, 1)) is None
    assert due_reminder(s, date(2027, 4, 1)) == Due(PLAN, "2027-Q2")


def test_checkin_in_last_days_with_open_goals():
    s = UserState(
        cadence="monthly",
        goals_due_in_period=2,
        open_goals_due_in_period=2,
        achievements_in_month=3,
    )
    assert due_reminder(s, date(2026, 12, 28)) is None
    assert due_reminder(s, date(2026, 12, 29)) == Due(CHECKIN, "2026-12")
    assert due_reminder(s, date(2026, 12, 31)) == Due(CHECKIN, "2026-12")


def test_checkin_when_no_achievement_logged_even_if_goals_done():
    s = UserState(cadence="monthly", goals_due_in_period=2, achievements_in_month=0)
    assert due_reminder(s, date(2026, 12, 30)) == Due(CHECKIN, "2026-12")


def test_no_checkin_when_all_done_and_logged():
    s = UserState(cadence="monthly", goals_due_in_period=2, achievements_in_month=1)
    assert due_reminder(s, date(2026, 12, 30)) is None


def test_idempotent_via_already_sent():
    s = UserState(cadence="monthly", already_sent={(PLAN, "2027-04")})
    assert due_reminder(s, date(2027, 4, 1)) is None


def test_gap_between_mails():
    s = UserState(cadence="monthly", last_sent_at=datetime(2027, 3, 29, 7, 0))
    assert due_reminder(s, date(2027, 3, 31)) is None  # 2 days
    assert due_reminder(s, date(2027, 4, 1)) == Due(PLAN, "2027-04")  # 3 days


def test_nudge_for_open_goals_without_recent_achievement():
    s = UserState(
        cadence="monthly",
        goals_due_in_period=1,
        open_goals_due_in_period=1,
        open_goals_total=1,
        achievements_in_month=1,
        last_achievement_on=date(2026, 11, 1),
    )
    assert due_reminder(s, date(2026, 12, 16)) == Due(NUDGE, "2026-12-16")


def test_no_nudge_with_recent_achievement_or_no_open_goals():
    recent = UserState(
        cadence="monthly",
        goals_due_in_period=1,
        open_goals_total=1,
        last_achievement_on=date(2026, 12, 1),
    )
    assert due_reminder(recent, date(2026, 12, 16)) is None
    none_open = UserState(cadence="monthly", goals_due_in_period=1, open_goals_total=0)
    assert due_reminder(none_open, date(2026, 12, 16)) is None


def test_nudge_needs_14_days_since_any_mail():
    base = dict(cadence="monthly", goals_due_in_period=1, open_goals_total=1)
    s = UserState(**base, last_sent_at=datetime(2026, 12, 5, 7, 0))
    assert due_reminder(s, date(2026, 12, 16)) is None  # 11 days
    s = UserState(**base, last_sent_at=datetime(2026, 12, 2, 7, 0))
    assert due_reminder(s, date(2026, 12, 16)) == Due(NUDGE, "2026-12-16")


def test_plan_beats_nudge_on_the_same_day():
    s = UserState(cadence="monthly", open_goals_total=2)
    assert due_reminder(s, date(2027, 4, 1)).kind == PLAN


def test_review_heads_up_defaults_to_the_start_of_the_first_quarter():
    s = UserState(cadence="monthly", goals_due_in_period=1)
    assert due_reminder(s, date(2027, 1, 2)) == Due(REVIEW, "2027-01-review")
    assert due_reminder(s, date(2027, 1, 10)) is None
    for month in (2, 3, 5, 6, 11, 12):
        assert due_reminder(s, date(2026, month, 1)) != Due(REVIEW, f"2026-{month:02d}-review")


def test_review_heads_up_follows_the_users_own_months():
    s = UserState(cadence="monthly", goals_due_in_period=1, review_months=(9,))
    assert due_reminder(s, date(2026, 8, 1)) == Due(REVIEW, "2026-08-review")
    assert due_reminder(s, date(2026, 5, 1)) is None


def test_review_heads_up_wraps_over_the_year_end():
    s = UserState(cadence="monthly", goals_due_in_period=1, review_months=(1,))
    assert due_reminder(s, date(2026, 12, 1)) == Due(REVIEW, "2026-12-review")


def test_review_heads_up_only_in_first_days_and_once():
    s = UserState(cadence="monthly", goals_due_in_period=1)
    s.review_months = (12,)
    assert due_reminder(s, date(2026, 11, 10)) is None
    s.already_sent.add((REVIEW, "2026-11-review"))
    assert due_reminder(s, date(2026, 11, 1)) is None


def test_quarterly_users_still_get_a_monthly_checkin():
    s = UserState(
        cadence="quarterly",
        goals_due_in_period=2,
        open_goals_due_in_period=2,
        achievements_in_month=1,
    )
    assert due_reminder(s, date(2027, 2, 27)) == Due(CHECKIN, "2027-02")  # not a quarter end
    assert due_reminder(s, date(2027, 2, 20)) is None


def test_monthly_checkin_asks_for_a_log_even_when_goals_are_done():
    s = UserState(cadence="quarterly", goals_due_in_period=1, achievements_in_month=0)
    assert due_reminder(s, date(2027, 5, 30)) == Due(CHECKIN, "2027-05")
