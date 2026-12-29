"""add revocable patient guest sessions and optional preferred name

Revision ID: 4adac6110e21
Revises: 0e6d1e2a6f34
Create Date: 2026-12-28
"""

from typing import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "4adac6110e21"
down_revision: str | Sequence[str] | None = "0e6d1e2a6f34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("patients", sa.Column("preferred_name", sa.String(length=80), nullable=True))
    with op.batch_alter_table("case_consents") as batch:
        batch.alter_column(
            "share_synthetic_location", new_column_name="share_location", existing_type=sa.Boolean()
        )
        batch.alter_column(
            "synthetic_latitude", new_column_name="latitude", existing_type=sa.Float()
        )
        batch.alter_column(
            "synthetic_longitude", new_column_name="longitude", existing_type=sa.Float()
        )
        batch.add_column(
            sa.Column(
                "location_is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
    op.create_table(
        "guest_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("token_digest", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_guest_sessions_patient_id", "guest_sessions", ["patient_id"])
    op.create_index(
        "ix_guest_sessions_token_digest", "guest_sessions", ["token_digest"], unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_guest_sessions_token_digest", table_name="guest_sessions")
    op.drop_index("ix_guest_sessions_patient_id", table_name="guest_sessions")
    op.drop_table("guest_sessions")
    with op.batch_alter_table("case_consents") as batch:
        batch.drop_column("location_is_synthetic")
        batch.alter_column(
            "share_location", new_column_name="share_synthetic_location", existing_type=sa.Boolean()
        )
        batch.alter_column(
            "latitude", new_column_name="synthetic_latitude", existing_type=sa.Float()
        )
        batch.alter_column(
            "longitude", new_column_name="synthetic_longitude", existing_type=sa.Float()
        )
    op.drop_column("patients", "preferred_name")
