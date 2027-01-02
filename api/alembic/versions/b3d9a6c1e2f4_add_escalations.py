"""add escalations

Revision ID: b3d9a6c1e2f4
Revises: f81b92e44d10
"""

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = "b3d9a6c1e2f4"
down_revision = "f81b92e44d10"
branch_labels = None
depends_on = None

TEXT = sqlmodel.sql.sqltypes.AutoString


def upgrade() -> None:
    op.create_table(
        "escalation",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("task_session_id", sa.Integer(), nullable=False),
        sa.Column("step_id", TEXT(), nullable=True),
        sa.Column("question", TEXT(), nullable=False),
        sa.Column("reason", TEXT(), nullable=False),
        sa.Column("evidence_ids", TEXT(), nullable=False),
        sa.Column("urgency", TEXT(), nullable=False),
        sa.Column("status", TEXT(), nullable=False),
        sa.Column("response", TEXT(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("answered_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["task_session_id"], ["tasksession.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_escalation_task_session_id", "escalation", ["task_session_id"])


def downgrade() -> None:
    op.drop_index("ix_escalation_task_session_id", table_name="escalation")
    op.drop_table("escalation")
