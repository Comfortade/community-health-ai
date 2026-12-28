"""add clinical urgency and synthetic facility matching

Revision ID: b8da0fa2791c
Revises: f3a914db62cc
Create Date: 2026-12-28
"""

from typing import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b8da0fa2791c"
down_revision: str | Sequence[str] | None = "f3a914db62cc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add new levels without interpreting any legacy urgency labels."""
    op.execute("UPDATE assessments SET provisional_urgency='uncertain' "
               "WHERE provisional_urgency NOT IN ('unassessed','uncertain')")
    with op.batch_alter_table("assessments") as batch:
        batch.drop_constraint("provisional_urgency", type_="check")
        batch.alter_column("provisional_urgency", new_column_name="clinical_urgency",
                           existing_type=sa.String(length=32), type_=sa.String(length=32),
                           existing_nullable=False, server_default="unassessed")
    op.create_check_constraint(
        "clinical_urgency", "assessments",
        "clinical_urgency IN ('unassessed','immediate','urgent',"
        "'lower_assessed_urgency','uncertain')",
    )

    op.create_table(
        "facilities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("facility_type", sa.String(length=100), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("address", sa.String(length=1000), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("emergency_services", sa.String(length=500), nullable=False),
        sa.Column(
            "availability",
            sa.Enum(
                "available", "unavailable", "unknown", name="facility_availability",
                native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("data_source", sa.String(length=500), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_id"),
    )
    op.create_table(
        "protocol_traces",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("protocol_version", sa.String(length=100), nullable=False),
        sa.Column("rule_ids", sa.JSON(), nullable=False),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("outcome", sa.String(length=100), nullable=False),
        sa.Column("actor_id", sa.String(length=200), nullable=False),
        sa.Column("override_reason", sa.String(length=2000), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_protocol_traces_case_id", "protocol_traces", ["case_id"])


def downgrade() -> None:
    """Drop Stage 7 tables and restore the legacy field with safe defaults."""
    op.drop_index("ix_protocol_traces_case_id", table_name="protocol_traces")
    op.drop_table("protocol_traces")
    op.drop_table("facilities")
    with op.batch_alter_table("assessments") as batch:
        batch.drop_constraint("clinical_urgency", type_="check")
        batch.alter_column("clinical_urgency", new_column_name="provisional_urgency",
                           existing_type=sa.String(length=32), type_=sa.String(length=32),
                           existing_nullable=False, server_default="unassessed")
    op.create_check_constraint(
        "provisional_urgency", "assessments",
        "provisional_urgency IN ('unassessed','routine','prompt','urgent','emergency')",
    )
