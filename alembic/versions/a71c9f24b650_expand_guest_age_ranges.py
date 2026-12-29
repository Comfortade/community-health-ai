"""expand guest age ranges from 18 through 69

Revision ID: a71c9f24b650
Revises: 4adac6110e21
Create Date: 2026-12-29
"""

from typing import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a71c9f24b650"
down_revision: str | Sequence[str] | None = "4adac6110e21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AGE_GROUPS = (
    "child, adolescent, age_18_29, age_30_39, age_40_49, age_50_59, "
    "age_60_69, age_70_plus, adult, older_adult"
)


def upgrade() -> None:
    with op.batch_alter_table("patients") as batch:
        batch.drop_constraint("patient_age_group", type_="check")
        batch.create_check_constraint(
            "patient_age_group",
            f"age_group IN ({', '.join(repr(item.strip()) for item in AGE_GROUPS.split(','))})",
        )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE patients SET age_group = CASE "
            "WHEN age_group = 'age_70_plus' THEN 'older_adult' "
            "WHEN age_group IN ('age_18_29', 'age_30_39', 'age_40_49', "
            "'age_50_59', 'age_60_69') THEN 'adult' ELSE age_group END"
        )
    )
    with op.batch_alter_table("patients") as batch:
        batch.drop_constraint("patient_age_group", type_="check")
        batch.create_check_constraint(
            "patient_age_group",
            "age_group IN ('child', 'adolescent', 'adult', 'older_adult')",
        )
