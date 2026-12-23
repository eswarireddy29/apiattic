"""Add server-side defaults to columns that only had Python-side ones.

Without these, any write that bypasses the ORM — raw SQL, a migration, psql —
fails with a NOT NULL violation on columns the application considers optional.

Revision ID: b7f3c21a9e04
Revises: 09469aa21c2b
"""

import sqlalchemy as sa
from alembic import op

revision = "b7f3c21a9e04"
down_revision = "09469aa21c2b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "spec_field",
        "deprecated",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.text("false"),
    )
    op.alter_column(
        "usage_bucket",
        "bucket_size",
        existing_type=sa.String(8),
        existing_nullable=False,
        server_default=sa.text("'hour'"),
    )
    op.alter_column(
        "usage_bucket",
        "count",
        existing_type=sa.BigInteger(),
        existing_nullable=False,
        server_default=sa.text("0"),
    )
    op.alter_column(
        "usage_bucket",
        "sample_rate",
        existing_type=sa.Float(),
        existing_nullable=False,
        server_default=sa.text("1.0"),
    )
    op.alter_column(
        "spec_version",
        "source",
        existing_type=sa.String(100),
        existing_nullable=False,
        server_default=sa.text("'manual'"),
    )
    op.alter_column(
        "verdict",
        "confidence",
        existing_type=sa.Float(),
        existing_nullable=False,
        server_default=sa.text("0.0"),
    )


def downgrade() -> None:
    op.alter_column(
        "verdict", "confidence", existing_type=sa.Float(), server_default=None
    )
    op.alter_column(
        "spec_version", "source", existing_type=sa.String(100), server_default=None
    )
    op.alter_column(
        "usage_bucket", "sample_rate", existing_type=sa.Float(), server_default=None
    )
    op.alter_column(
        "usage_bucket", "count", existing_type=sa.BigInteger(), server_default=None
    )
    op.alter_column(
        "usage_bucket", "bucket_size", existing_type=sa.String(8), server_default=None
    )
    op.alter_column(
        "spec_field", "deprecated", existing_type=sa.Boolean(), server_default=None
    )
