"""Mark API keys that may read but not write.

Revision ID: c4a8e51d2b37
Revises: b7f3c21a9e04
"""

import sqlalchemy as sa
from alembic import op

revision = "c4a8e51d2b37"
down_revision = "b7f3c21a9e04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "api_key",
        sa.Column(
            "read_only",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("api_key", "read_only")
