"""add versioned knowledge sources and pgvector-ready sections

Revision ID: 31c7e14bf18a
Revises: d0780b82c2c0
Create Date: 2026-12-27
"""

from typing import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op

revision: str = "31c7e14bf18a"
down_revision: str | Sequence[str] | None = "d0780b82c2c0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create traceable document/section records; enable vector only on PostgreSQL."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("source_version", sa.String(length=100), nullable=False),
        sa.Column("license_identifier", sa.String(length=200), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=True),
        sa.Column("synthetic_fixture", sa.Boolean(), nullable=False),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_sha256 IS NULL OR length(source_sha256) = 64",
            name="ck_knowledge_sources_sha256_length",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_knowledge_sources_sha256", "knowledge_sources", ["source_sha256"]
    )
    op.create_table(
        "knowledge_sections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("heading", sa.String(length=300), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector().with_variant(sa.JSON(), "sqlite"), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_sections_source_id", "knowledge_sections", ["source_id"])


def downgrade() -> None:
    """Remove project knowledge tables while leaving the shared extension intact."""
    op.drop_index("ix_knowledge_sections_source_id", table_name="knowledge_sections")
    op.drop_table("knowledge_sections")
    op.drop_index("ix_knowledge_sources_sha256", table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
