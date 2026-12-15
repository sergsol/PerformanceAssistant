"""Regression guard for the launch promise: /api/assess never stores anything.

Row counts are taken across every table (so a future table is covered automatically)
and the unique self-report text must not reach the logs.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date

from sqlalchemy import text
from sqlmodel import Session, SQLModel

from app.db.models import Assessment, User
from app.db.session import engine

MARKER = "UNIQUE-MARKER-7c1e4b"
SELF_REPORT = (
    f"{MARKER} I wrote the test strategy before any code, presented the contract-testing "
    "pattern to three squads and caught breaking changes before staging. Two risk areas with "
    "zero coverage were identified and closed. I also mentored two junior testers, reviewed "
    "their pull requests and ran a weekly quality sync with the product owner, which cut "
    "escaped defects by a third over the quarter. I documented the release checklist and "
    "the rollback plan for the payments team."
)


def _row_counts() -> dict[str, int]:
    with engine.connect() as conn:
        return {
            t.name: conn.execute(text(f'SELECT COUNT(*) FROM "{t.name}"')).scalar()
            for t in SQLModel.metadata.sorted_tables
        }


def _seed_user() -> None:
    with Session(engine) as s:
        user = User(email="seed@example.com", plan="paid")
        s.add(user)
        s.flush()
        s.add(
            Assessment(
                user_id=user.id,
                taken_at=date(2026, 1, 1),
                scorecard_role="senior_qa",
                overall_band="Meets",
                result={"overall_band": "Meets"},
            )
        )
        s.commit()


def test_anonymous_assess_writes_no_rows(client):
    before = _row_counts()
    assert client.post("/api/assess", json={"self_report": SELF_REPORT}).status_code == 200
    assert _row_counts() == before


def test_assess_with_a_session_header_still_writes_nothing(client):
    """A signed-in caller gets no automatic saving either: save is a separate explicit call."""
    _seed_user()
    before = _row_counts()
    resp = client.post(
        "/api/assess",
        json={"self_report": SELF_REPORT},
        headers={"Authorization": f"Bearer {uuid.uuid4()}"},
    )
    assert resp.status_code == 200
    assert _row_counts() == before


def test_self_report_text_never_reaches_the_logs(client, caplog):
    caplog.set_level(logging.DEBUG)
    client.post("/api/assess", json={"self_report": SELF_REPORT})
    assert MARKER not in caplog.text


def test_self_report_text_is_in_no_table(client):
    client.post("/api/assess", json={"self_report": SELF_REPORT})
    with engine.connect() as conn:
        for t in SQLModel.metadata.sorted_tables:
            for row in conn.execute(text(f'SELECT * FROM "{t.name}"')):
                assert MARKER not in repr(row)
