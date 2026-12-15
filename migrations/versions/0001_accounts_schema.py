"""Accounts schema; drop the legacy password/self_report tables.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

LEGACY_TABLES = ("refreshtoken", "assessment", "profile", "user")


def _ts() -> sa.DateTime:
    return sa.DateTime(timezone=True)


def _drop_legacy() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    # The legacy stack was never enabled in production. Refuse to destroy data if that is wrong.
    for name in LEGACY_TABLES:
        if name in existing:
            count = bind.execute(sa.text(f'SELECT COUNT(*) FROM "{name}"')).scalar()
            if count:
                raise RuntimeError(
                    f"Legacy table {name!r} holds {count} rows; refusing to drop it. "
                    "Export or remove them deliberately, then rerun."
                )
    for name in LEGACY_TABLES:
        if name in existing:
            op.drop_table(name)


def upgrade() -> None:
    _drop_legacy()
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("plan", sa.String(32), nullable=False),
        sa.Column("terms_version", sa.String(32)),
        sa.Column("created_at", _ts(), nullable=False),
        sa.Column("last_login_at", _ts()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "identities",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("subject", sa.String(320), nullable=False),
        sa.UniqueConstraint("provider", "subject", name="uq_identity_provider_subject"),
    )
    op.create_index("ix_identities_user_id", "identities", ["user_id"])
    op.create_table(
        "magic_links",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("expires_at", _ts(), nullable=False),
        sa.Column("used_at", _ts()),
    )
    op.create_index("ix_magic_links_email", "magic_links", ["email"])
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", _ts(), nullable=False),
        sa.Column("revoked_at", _ts()),
        sa.Column("created_at", _ts(), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_table(
        "assessments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("taken_at", sa.Date(), nullable=False),
        sa.Column("scorecard_role", sa.String(64), nullable=False),
        sa.Column("overall_band", sa.String(16), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("result", json_type, nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("label", sa.String(120)),
        sa.Column("created_at", _ts(), nullable=False),
    )
    op.create_index("ix_assessments_user_taken", "assessments", ["user_id", "taken_at"])


def downgrade() -> None:
    # The legacy tables are not recreated: they held a design that must not come back.
    for name in ("assessments", "refresh_tokens", "magic_links", "identities", "users"):
        op.drop_table(name)
