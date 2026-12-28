"""add password sessions and worker task-pack assignments

Revision ID: f81b92e44d10
Revises: c4a8e2f1b6d9
"""

import sqlalchemy as sa
from alembic import op

revision = "f81b92e44d10"
down_revision = "c4a8e2f1b6d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("worker", sa.Column("password_hash", sa.String(), nullable=True))
    op.add_column(
        "worker",
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    op.create_table(
        "authsession",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["worker_id"], ["worker.id"]),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_authsession_worker_id", "authsession", ["worker_id"])
    op.create_index("ix_authsession_token_hash", "authsession", ["token_hash"])

    op.create_table(
        "workertaskpack",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("task_pack_id", sa.Integer(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["worker.id"]),
        sa.ForeignKeyConstraint(["task_pack_id"], ["taskpack.id"]),
        sa.UniqueConstraint("worker_id", "task_pack_id", name="uq_worker_task_pack"),
    )
    op.create_index("ix_workertaskpack_worker_id", "workertaskpack", ["worker_id"])
    op.create_index(
        "ix_workertaskpack_task_pack_id", "workertaskpack", ["task_pack_id"]
    )

    # Keep the existing demo worker and its history. Give only that account the
    # task packs that were already present before account-scoped access existed.
    op.execute(
        "UPDATE worker SET is_demo = 1 WHERE id = "
        "(SELECT id FROM worker WHERE lower(name) = 'isha' AND is_active = 1 "
        "ORDER BY id LIMIT 1)"
    )
    op.execute(
        "INSERT INTO workertaskpack (worker_id, task_pack_id, assigned_at) "
        "SELECT worker.id, taskpack.id, CURRENT_TIMESTAMP "
        "FROM worker JOIN taskpack ON taskpack.is_active = 1 "
        "WHERE worker.is_demo = 1"
    )


def downgrade() -> None:
    op.drop_index("ix_workertaskpack_task_pack_id", table_name="workertaskpack")
    op.drop_index("ix_workertaskpack_worker_id", table_name="workertaskpack")
    op.drop_table("workertaskpack")
    op.drop_index("ix_authsession_token_hash", table_name="authsession")
    op.drop_index("ix_authsession_worker_id", table_name="authsession")
    op.drop_table("authsession")
    op.drop_column("worker", "is_demo")
    op.drop_column("worker", "password_hash")
