"""add consent, simulated referrals and durable notification outbox

Revision ID: 0e6d1e2a6f34
Revises: b8da0fa2791c
Create Date: 2026-12-28
"""

from typing import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0e6d1e2a6f34"
down_revision: str | Sequence[str] | None = "b8da0fa2791c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("patients", sa.Column("demo_account_id", sa.String(100), nullable=True))
    op.execute("UPDATE patients SET demo_account_id='patient-demo' WHERE demo_account_id IS NULL")
    op.alter_column("patients", "demo_account_id", nullable=False, server_default="patient-demo")

    with op.batch_alter_table("case_events") as batch:
        batch.drop_constraint("case_event_type", type_="check")
        batch.create_check_constraint(
            "case_event_type",
            "event_type IN ('case_created','evidence_added','status_changed',"
            "'assessment_updated','clarification_requested','patient_response_received',"
            "'referral_created','referral_accepted','referral_declined',"
            "'patient_journey_updated','clinician_reviewed')",
        )

    op.create_table(
        "case_consents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_account_id", sa.String(100), nullable=False),
        sa.Column("share_case_details", sa.Boolean(), nullable=False),
        sa.Column("share_synthetic_location", sa.Boolean(), nullable=False),
        sa.Column("synthetic_latitude", sa.Float(), nullable=True),
        sa.Column("synthetic_longitude", sa.Float(), nullable=True),
        sa.Column(
            "recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["case_id"], ["patient_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
    )
    op.create_table(
        "referrals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "accepted", "declined", "expired", "cancelled",
                    name="referral_status", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column(
            "journey_status",
            sa.Enum("awaiting_referral", "en_route", "arrived", "admitted", "receiving_care",
                    "completed", name="patient_journey_status", native_enum=False,
                    create_constraint=True),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(160), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["case_id"], ["patient_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_referral_idempotency"),
    )
    op.create_index("ix_referrals_case_id", "referrals", ["case_id"])
    op.create_index("ix_referrals_facility_id", "referrals", ["facility_id"])
    op.create_index(
        "uq_one_accepted_referral_per_case", "referrals", ["case_id"], unique=True,
        postgresql_where=sa.text("status = 'accepted'"),
        sqlite_where=sa.text("status = 'accepted'"),
    )
    op.create_table(
        "transactional_outbox",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(160), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("recipient_role", sa.String(30), nullable=False),
        sa.Column("recipient_id", sa.String(160), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["case_id"], ["patient_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_transactional_outbox_case_id", "transactional_outbox", ["case_id"])
    op.create_table(
        "notification_records",
        sa.Column("sequence", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_role", sa.String(30), nullable=False),
        sa.Column("recipient_id", sa.String(160), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("simulated", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("sequence"),
        sa.UniqueConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )


def downgrade() -> None:
    op.drop_table("notification_records")
    op.drop_index("ix_transactional_outbox_case_id", table_name="transactional_outbox")
    op.drop_table("transactional_outbox")
    op.drop_index("uq_one_accepted_referral_per_case", table_name="referrals")
    op.drop_index("ix_referrals_facility_id", table_name="referrals")
    op.drop_index("ix_referrals_case_id", table_name="referrals")
    op.drop_table("referrals")
    op.drop_table("case_consents")
    with op.batch_alter_table("case_events") as batch:
        batch.drop_constraint("case_event_type", type_="check")
        batch.create_check_constraint(
            "case_event_type",
            "event_type IN ('case_created','evidence_added','status_changed',"
            "'assessment_updated','clarification_requested','patient_response_received')",
        )
    op.drop_column("patients", "demo_account_id")
