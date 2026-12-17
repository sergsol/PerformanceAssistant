"""Billing: provider customer/subscription state and processed event ids.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def _ts() -> sa.DateTime:
    return sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "billing_accounts",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("paddle_customer_id", sa.String(64), nullable=True),
        sa.Column("paddle_subscription_id", sa.String(64), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("paid_until", _ts(), nullable=True),
        sa.Column("grace_until", _ts(), nullable=True),
        sa.Column("last_event_at", _ts(), nullable=True),
        sa.Column("updated_at", _ts(), nullable=False),
    )
    op.create_index(
        "ix_billing_accounts_paddle_customer_id", "billing_accounts", ["paddle_customer_id"]
    )
    op.create_index(
        "ix_billing_accounts_paddle_subscription_id",
        "billing_accounts",
        ["paddle_subscription_id"],
    )
    op.create_table(
        "billing_events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("occurred_at", _ts(), nullable=False),
        sa.Column("received_at", _ts(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("billing_events")
    op.drop_index("ix_billing_accounts_paddle_subscription_id", table_name="billing_accounts")
    op.drop_index("ix_billing_accounts_paddle_customer_id", table_name="billing_accounts")
    op.drop_table("billing_accounts")
