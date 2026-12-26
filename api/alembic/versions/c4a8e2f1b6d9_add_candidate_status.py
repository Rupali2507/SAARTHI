"""add candidate status

Revision ID: c4a8e2f1b6d9
Revises: b7f1c2a9d4e3
"""

import sqlalchemy as sa
from alembic import op

revision = "c4a8e2f1b6d9"
down_revision = "b7f1c2a9d4e3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "candidatevalue",
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
    )


def downgrade() -> None:
    op.drop_column("candidatevalue", "status")
