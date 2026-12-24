"""add evidence and observations (replaces fieldvalue)

Revision ID: a1b2c3d4e5f6
Revises: 59117bc0d663
"""

import hashlib
from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "59117bc0d663"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _text(name, nullable=False):
    return sa.Column(name, sqlmodel.sql.sqltypes.AutoString(), nullable=nullable)


def _id():
    return sa.Column("id", sa.Integer(), primary_key=True)


def _session_id():
    return sa.Column(
        "task_session_id", sa.Integer(), sa.ForeignKey("tasksession.id"), nullable=False
    )


def _time(name):
    return sa.Column(name, sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "evidence",
        _id(),
        _session_id(),
        _text("step_id", True),
        _text("type"),
        sa.Column("content", sa.Text(), nullable=True),
        _text("capture_method"),
        _text("source_ref", True),
        _text("sha256", True),
        sa.Column("supersedes_id", sa.Integer(), sa.ForeignKey("evidence.id")),
        _time("created_at"),
    )
    op.create_index("ix_evidence_task_session_id", "evidence", ["task_session_id"])

    op.create_table(
        "observation",
        _id(),
        _session_id(),
        _text("field_id"),
        sa.Column("version", sa.Integer(), nullable=False),
        _text("value", True),
        _text("unit", True),
        _text("status"),
        _text("source_type"),
        _text("source_ref", True),
        sa.Column("confidence", sa.Float(), nullable=True),
        _text("reason", True),
        sa.Column("superseded", sa.Boolean(), nullable=False),
        _time("created_at"),
        sa.UniqueConstraint("task_session_id", "field_id", "version"),
    )
    op.create_index(
        "ix_observation_task_session_id", "observation", ["task_session_id"]
    )

    op.create_table(
        "observationevidence",
        sa.Column(
            "observation_id",
            sa.Integer(),
            sa.ForeignKey("observation.id"),
            primary_key=True,
        ),
        sa.Column(
            "evidence_id", sa.Integer(), sa.ForeignKey("evidence.id"), primary_key=True
        ),
    )

    _copy_old_values()
    op.drop_table("fieldvalue")


def _copy_old_values() -> None:
    bind = op.get_bind()
    rows = (
        bind.execute(sa.text("SELECT * FROM fieldvalue ORDER BY id")).mappings().all()
    )
    for number, row in enumerate(rows, start=1):
        values = dict(row)
        values["number"] = number
        values["sha256"] = hashlib.sha256(row["value"].encode("utf-8")).hexdigest()
        values["status"] = (
            "confirmed" if row["source_type"] == "manual" else "unverified"
        )
        bind.execute(
            sa.text(
                "INSERT INTO evidence (id, task_session_id, type, content,"
                " capture_method, source_ref, sha256, created_at) VALUES (:number,"
                " :task_session_id, 'form', :value, 'form', :source_ref, :sha256,"
                " :updated_at)"
            ),
            values,
        )
        bind.execute(
            sa.text(
                "INSERT INTO observation (id, task_session_id, field_id, version,"
                " value, status, source_type, source_ref, confidence, superseded,"
                " created_at) VALUES (:number, :task_session_id, :field_id, 1,"
                " :value, :status, :source_type, :source_ref, :confidence, 0,"
                " :updated_at)"
            ),
            values,
        )
        bind.execute(
            sa.text("INSERT INTO observationevidence VALUES (:number, :number)"), values
        )


def downgrade() -> None:
    op.create_table(
        "fieldvalue",
        _id(),
        _session_id(),
        _text("field_id"),
        _text("value"),
        _text("source_type"),
        _text("source_ref", True),
        sa.Column("confidence", sa.Float(), nullable=True),
        _time("updated_at"),
        sa.UniqueConstraint("task_session_id", "field_id"),
    )
    op.create_index("ix_fieldvalue_task_session_id", "fieldvalue", ["task_session_id"])
    op.execute(
        "INSERT INTO fieldvalue (task_session_id, field_id, value, source_type,"
        " source_ref, confidence, updated_at) SELECT task_session_id, field_id,"
        " value, source_type, source_ref, confidence, created_at FROM observation"
        " WHERE superseded = 0 AND value IS NOT NULL"
    )
    op.drop_table("observationevidence")
    op.drop_table("observation")
    op.drop_table("evidence")
