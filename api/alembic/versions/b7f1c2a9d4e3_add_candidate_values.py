"""add candidate values"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "b7f1c2a9d4e3"
down_revision: str | Sequence[str] | None = "25c32e6f06d9"
branch_labels = None
depends_on = None

TEXT = sqlmodel.sql.sqltypes.AutoString()


def upgrade() -> None:
    op.create_table(
        "candidatevalue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_session_id", sa.Integer(), nullable=False),
        sa.Column("field_id", TEXT, nullable=False),
        sa.Column("value", TEXT, nullable=False),
        sa.Column("unit", TEXT, nullable=True),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("quote", TEXT, nullable=False),
        sa.Column("locator", TEXT, nullable=False),
        sa.Column("extractor", TEXT, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["task_session_id"], ["tasksession.id"]),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"]),
    )
    for column in ("task_session_id", "evidence_id"):
        op.create_index(f"ix_candidatevalue_{column}", "candidatevalue", [column])


def downgrade() -> None:
    op.drop_table("candidatevalue")
