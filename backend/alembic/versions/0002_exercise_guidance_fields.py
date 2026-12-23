"""Add form_cues and default_rest_seconds guidance fields to exercises.

Revision ID: 0002_exercise_guidance_fields
Revises: 0001_initial_schema
Create Date: 2026-12-22 23:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_exercise_guidance_fields"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "exercises",
        sa.Column(
            "form_cues",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "exercises",
        sa.Column(
            "default_rest_seconds",
            sa.Integer(),
            server_default=sa.text("90"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_exercises_default_rest_seconds_range",
        "exercises",
        "default_rest_seconds BETWEEN 30 AND 300",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_exercises_default_rest_seconds_range",
        "exercises",
        type_="check",
    )
    op.drop_column("exercises", "default_rest_seconds")
    op.drop_column("exercises", "form_cues")
