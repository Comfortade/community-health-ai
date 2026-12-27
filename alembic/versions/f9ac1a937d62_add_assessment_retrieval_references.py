"""add traceable retrieval references to assessment responses

Revision ID: f9ac1a937d62
Revises: 31c7e14bf18a
Create Date: 2026-12-27
"""

from typing import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f9ac1a937d62"
down_revision: str | Sequence[str] | None = "31c7e14bf18a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Store section references separately from patient evidence arrays."""
    op.add_column(
        "assessments",
        sa.Column(
            "retrieval_references",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Drop the retrieval-reference response field."""
    op.drop_column("assessments", "retrieval_references")
