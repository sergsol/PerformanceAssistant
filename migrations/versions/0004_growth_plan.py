"""Growth plan: target level on user_prefs and adopted goals.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_prefs", sa.Column("target_role", sa.String(64), nullable=True))
    op.create_table(
        "growth_goals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(120), nullable=False),
        sa.Column("text", sa.String(300), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_goals_user_id", "growth_goals", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_growth_goals_user_id", table_name="growth_goals")
    op.drop_table("growth_goals")
    op.drop_column("user_prefs", "target_role")
