"""Achievements log and per-user prefs (consent, prompt dismissal).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _user_fk() -> sa.ForeignKey:
    return sa.ForeignKey("users.id", ondelete="CASCADE")


def upgrade() -> None:
    op.create_table(
        "user_prefs",
        sa.Column("user_id", sa.Uuid(), _user_fk(), primary_key=True),
        sa.Column("achievements_consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("prompt_dismissed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "achievements",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("text", sa.String(1000), nullable=False),
        sa.Column("dimension", sa.String(120), nullable=True),
        sa.Column("impact_what", sa.String(300), nullable=True),
        sa.Column("impact_before", sa.String(100), nullable=True),
        sa.Column("impact_after", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_achievements_user_date", "achievements", ["user_id", "occurred_on"])


def downgrade() -> None:
    op.drop_index("ix_achievements_user_date", table_name="achievements")
    op.drop_table("achievements")
    op.drop_table("user_prefs")
