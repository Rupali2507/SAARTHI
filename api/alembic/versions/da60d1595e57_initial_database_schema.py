"""Initial database schema baseline."""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "da60d1595e57"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _text(name):
    return sa.Column(name, sqlmodel.sql.sqltypes.AutoString(), nullable=False)


def _time(name, nullable=False):
    return sa.Column(name, sqlmodel.sql.sqltypes.UTCDateTime(), nullable=nullable)


def _id():
    return sa.Column("id", sa.Integer(), primary_key=True)


def _link(name, target):
    return sa.Column(name, sa.Integer(), sa.ForeignKey(target), nullable=False)


def upgrade() -> None:
    """Create each first table only if it is missing (older databases have them)."""
    existing = set(sa.inspect(op.get_bind()).get_table_names())

    if "worker" not in existing:
        op.create_table(
            "worker",
            _id(),
            _text("name"),
            _text("phone"),
            _text("role"),
            sa.Column("is_active", sa.Boolean(), nullable=False),
        )
        op.create_index("ix_worker_phone", "worker", ["phone"])

    if "taskpack" not in existing:
        op.create_table(
            "taskpack",
            _id(),
            _text("pack_id"),
            sa.Column("version", sa.Integer(), nullable=False),
            _text("title"),
            sa.Column("definition_json", sa.Text(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            _time("created_at"),
        )
        op.create_index("ix_taskpack_pack_id", "taskpack", ["pack_id"])

    if "tasksession" not in existing:
        op.create_table(
            "tasksession",
            _id(),
            _link("worker_id", "worker.id"),
            _link("task_pack_id", "taskpack.id"),
            _text("status"),
            _time("started_at", nullable=True),
            _time("completed_at", nullable=True),
            _time("created_at"),
        )

    if "auditlog" not in existing:
        op.create_table(
            "auditlog",
            _id(),
            _link("task_session_id", "tasksession.id"),
            _text("event_type"),
            _text("description"),
            _time("created_at"),
        )


def downgrade() -> None:
    """The first tables hold all the data, so they are left in place."""
