"""Goal reminders: goal periods, reminder consent and send log.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("growth_goals", sa.Column("period", sa.String(8), nullable=True))
    op.add_column("growth_goals", sa.Column("due_on", sa.Date(), nullable=True))
    op.create_table(
        "reminder_prefs",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("cadence", sa.String(16), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_months", sa.JSON(), nullable=True),
        sa.Column("unsubscribed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "reminder_log",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("period_key", sa.String(16), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "kind", "period_key", name="uq_reminder_once"),
    )
    op.create_index("ix_reminder_log_user_id", "reminder_log", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_reminder_log_user_id", table_name="reminder_log")
    op.drop_table("reminder_log")
    op.drop_table("reminder_prefs")
    op.drop_column("growth_goals", "due_on")
    op.drop_column("growth_goals", "period")
