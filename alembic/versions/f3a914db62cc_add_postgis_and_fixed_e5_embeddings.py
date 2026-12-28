"""enable postgis and fix E5 vector dimensions

Revision ID: f3a914db62cc
Revises: f9ac1a937d62
Create Date: 2026-12-28
"""

from typing import Sequence

from pgvector.sqlalchemy import Vector

from alembic import op

revision: str = "f3a914db62cc"
down_revision: str | Sequence[str] | None = "f9ac1a937d62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Enable PostGIS and constrain knowledge embeddings to E5-small's size."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        op.alter_column(
            "knowledge_sections",
            "embedding",
            existing_type=Vector(),
            type_=Vector(384),
            existing_nullable=True,
            postgresql_using="embedding::vector(384)",
        )


def downgrade() -> None:
    """Restore an unconstrained pgvector column but retain shared extensions."""
    if op.get_bind().dialect.name == "postgresql":
        op.alter_column(
            "knowledge_sections",
            "embedding",
            existing_type=Vector(384),
            type_=Vector(),
            existing_nullable=True,
            postgresql_using="embedding::vector",
        )
