"""Initial normalized 10-table schema for IronTrack SaaS.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-22 22:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("unit_preference", sa.String(length=10), server_default="kg", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "unit_preference IN ('kg', 'lbs')",
            name="ck_users_unit_preference_valid",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # 2. refresh_tokens
    op.create_table(
        "refresh_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_token_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_refresh_tokens_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["replaced_by_token_id"],
            ["refresh_tokens.id"],
            name="fk_refresh_tokens_replaced_by_token_id_refresh_tokens",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
    )
    op.create_index(
        "ix_refresh_tokens_user_id_revoked_at",
        "refresh_tokens",
        ["user_id", "revoked_at"],
        unique=False,
    )

    # 3. exercises
    op.create_table(
        "exercises",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("equipment", sa.String(length=30), nullable=False),
        sa.Column("is_compound", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "default_increment_kg",
            sa.Numeric(precision=4, scale=2),
            server_default=sa.text("2.50"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "equipment IN ('barbell', 'dumbbell', 'machine', 'cable', 'bodyweight', 'kettlebell', 'other')",
            name="ck_exercises_equipment_valid",
        ),
        sa.CheckConstraint(
            "default_increment_kg > 0",
            name="ck_exercises_default_increment_positive",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_exercises_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_exercises"),
    )
    op.create_index(
        "ix_exercises_user_id_is_compound",
        "exercises",
        ["user_id", "is_compound"],
        unique=False,
    )
    op.create_index(
        "uq_exercises_global_lower_name",
        "exercises",
        [sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("user_id IS NULL"),
    )
    op.create_index(
        "uq_exercises_user_lower_name",
        "exercises",
        ["user_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )

    # 4. exercise_muscle_groups
    op.create_table(
        "exercise_muscle_groups",
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("muscle_group", sa.String(length=30), nullable=False),
        sa.Column("role", sa.String(length=15), nullable=False),
        sa.Column("volume_factor", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.CheckConstraint(
            "muscle_group IN ('chest', 'back', 'shoulders', 'quads', 'hamstrings', 'glutes', "
            "'biceps', 'triceps', 'calves', 'core', 'forearms', 'traps')",
            name="ck_exercise_muscle_groups_muscle_group_valid",
        ),
        sa.CheckConstraint(
            "role IN ('primary', 'secondary')",
            name="ck_exercise_muscle_groups_role_valid",
        ),
        sa.CheckConstraint(
            "(role = 'primary' AND volume_factor = 1.00) OR "
            "(role = 'secondary' AND volume_factor = 0.50)",
            name="ck_exercise_muscle_groups_volume_factor_matches_role",
        ),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
            name="fk_exercise_muscle_groups_exercise_id_exercises",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("exercise_id", "muscle_group", name="pk_exercise_muscle_groups"),
    )
    op.create_index(
        "uq_exercise_muscle_groups_single_primary",
        "exercise_muscle_groups",
        ["exercise_id"],
        unique=True,
        postgresql_where=sa.text("role = 'primary'"),
    )
    op.create_index(
        "ix_exercise_muscle_groups_muscle_group_role",
        "exercise_muscle_groups",
        ["muscle_group", "role"],
        unique=False,
    )

    # 5. routines
    op.create_table(
        "routines",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_routines_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_routines"),
    )
    op.create_index(
        "ix_routines_user_id_is_active",
        "routines",
        ["user_id", "is_active"],
        unique=False,
    )

    # 6. routine_days
    op.create_table(
        "routine_days",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("routine_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("day_order", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("day_order >= 1", name="ck_routine_days_day_order_positive"),
        sa.ForeignKeyConstraint(
            ["routine_id"],
            ["routines.id"],
            name="fk_routine_days_routine_id_routines",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_routine_days"),
        sa.UniqueConstraint("routine_id", "day_order", name="uq_routine_days_routine_id_day_order"),
    )

    # 7. routine_exercises
    op.create_table(
        "routine_exercises",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("routine_day_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.Column("target_sets", sa.SmallInteger(), nullable=False),
        sa.Column("rep_range_min", sa.SmallInteger(), nullable=False),
        sa.Column("rep_range_max", sa.SmallInteger(), nullable=False),
        sa.Column("target_rpe", sa.Numeric(precision=3, scale=1), nullable=True),
        sa.Column("rest_seconds", sa.SmallInteger(), server_default=sa.text("120"), nullable=False),
        sa.Column(
            "progression_increment_kg",
            sa.Numeric(precision=4, scale=2),
            server_default=sa.text("2.50"),
            nullable=False,
        ),
        sa.CheckConstraint("sort_order >= 1", name="ck_routine_exercises_sort_order_positive"),
        sa.CheckConstraint(
            "target_sets BETWEEN 1 AND 20",
            name="ck_routine_exercises_target_sets_range",
        ),
        sa.CheckConstraint(
            "rep_range_min >= 1",
            name="ck_routine_exercises_rep_range_min_positive",
        ),
        sa.CheckConstraint(
            "rep_range_max >= rep_range_min",
            name="ck_routine_exercises_rep_range_max_gte_min",
        ),
        sa.CheckConstraint(
            "target_rpe IS NULL OR (target_rpe >= 5.0 AND target_rpe <= 10.0)",
            name="ck_routine_exercises_target_rpe_range",
        ),
        sa.CheckConstraint(
            "rest_seconds BETWEEN 15 AND 600",
            name="ck_routine_exercises_rest_seconds_range",
        ),
        sa.CheckConstraint(
            "progression_increment_kg > 0",
            name="ck_routine_exercises_progression_increment_positive",
        ),
        sa.ForeignKeyConstraint(
            ["routine_day_id"],
            ["routine_days.id"],
            name="fk_routine_exercises_routine_day_id_routine_days",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
            name="fk_routine_exercises_exercise_id_exercises",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_routine_exercises"),
    )
    op.create_index(
        "ix_routine_exercises_day_sort",
        "routine_exercises",
        ["routine_day_id", "sort_order"],
        unique=False,
    )

    # 8. workout_sessions
    op.create_table(
        "workout_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("routine_day_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="ck_workout_sessions_completed_after_started",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_workout_sessions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["routine_day_id"],
            ["routine_days.id"],
            name="fk_workout_sessions_routine_day_id_routine_days",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workout_sessions"),
    )
    op.create_index(
        "ix_workout_sessions_user_started_at",
        "workout_sessions",
        ["user_id", sa.text("started_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_workout_sessions_user_completed_at",
        "workout_sessions",
        ["user_id", sa.text("completed_at DESC")],
        unique=False,
    )

    # 9. workout_sets
    op.create_table(
        "workout_sets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("set_order", sa.SmallInteger(), nullable=False),
        sa.Column("set_type", sa.String(length=20), server_default="working", nullable=False),
        sa.Column("weight_kg", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("reps", sa.SmallInteger(), nullable=False),
        sa.Column("rpe", sa.Numeric(precision=3, scale=1), nullable=True),
        sa.Column(
            "estimated_1rm",
            sa.Numeric(precision=6, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("set_order >= 1", name="ck_workout_sets_set_order_positive"),
        sa.CheckConstraint(
            "set_type IN ('warmup', 'working', 'dropset', 'failure')",
            name="ck_workout_sets_set_type_valid",
        ),
        sa.CheckConstraint("weight_kg >= 0", name="ck_workout_sets_weight_non_negative"),
        sa.CheckConstraint("reps BETWEEN 0 AND 100", name="ck_workout_sets_reps_range"),
        sa.CheckConstraint(
            "rpe IS NULL OR (rpe >= 1.0 AND rpe <= 10.0)",
            name="ck_workout_sets_rpe_range",
        ),
        sa.CheckConstraint(
            "estimated_1rm >= 0",
            name="ck_workout_sets_estimated_1rm_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["workout_sessions.id"],
            name="fk_workout_sets_session_id_workout_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
            name="fk_workout_sets_exercise_id_exercises",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workout_sets"),
    )
    op.create_index(
        "ix_workout_sets_session_exercise_order",
        "workout_sets",
        ["session_id", "exercise_id", "set_order"],
        unique=False,
    )
    op.create_index(
        "ix_workout_sets_exercise_session",
        "workout_sets",
        ["exercise_id", "session_id"],
        unique=False,
    )
    op.create_index(
        "ix_workout_sets_exercise_created_at",
        "workout_sets",
        ["exercise_id", sa.text("created_at DESC")],
        unique=False,
    )

    # 10. bodyweight_logs
    op.create_table(
        "bodyweight_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("logged_date", sa.Date(), nullable=False),
        sa.Column("weight_kg", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "weight_kg BETWEEN 20.00 AND 400.00",
            name="ck_bodyweight_logs_weight_kg_range",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_bodyweight_logs_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bodyweight_logs"),
        sa.UniqueConstraint("user_id", "logged_date", name="uq_bodyweight_logs_user_id_logged_date"),
    )
    op.create_index(
        "ix_bodyweight_logs_user_date_desc",
        "bodyweight_logs",
        ["user_id", sa.text("logged_date DESC")],
        unique=False,
    )


def downgrade() -> None:
    # Drop tables and explicit indexes in strict reverse dependency order
    op.drop_index("ix_bodyweight_logs_user_date_desc", table_name="bodyweight_logs")
    op.drop_table("bodyweight_logs")

    op.drop_index("ix_workout_sets_exercise_created_at", table_name="workout_sets")
    op.drop_index("ix_workout_sets_exercise_session", table_name="workout_sets")
    op.drop_index("ix_workout_sets_session_exercise_order", table_name="workout_sets")
    op.drop_table("workout_sets")

    op.drop_index("ix_workout_sessions_user_completed_at", table_name="workout_sessions")
    op.drop_index("ix_workout_sessions_user_started_at", table_name="workout_sessions")
    op.drop_table("workout_sessions")

    op.drop_index("ix_routine_exercises_day_sort", table_name="routine_exercises")
    op.drop_table("routine_exercises")

    op.drop_table("routine_days")

    op.drop_index("ix_routines_user_id_is_active", table_name="routines")
    op.drop_table("routines")

    op.drop_index(
        "ix_exercise_muscle_groups_muscle_group_role",
        table_name="exercise_muscle_groups",
    )
    op.drop_index(
        "uq_exercise_muscle_groups_single_primary",
        table_name="exercise_muscle_groups",
    )
    op.drop_table("exercise_muscle_groups")

    op.drop_index("uq_exercises_user_lower_name", table_name="exercises")
    op.drop_index("uq_exercises_global_lower_name", table_name="exercises")
    op.drop_index("ix_exercises_user_id_is_compound", table_name="exercises")
    op.drop_table("exercises")

    op.drop_index("ix_refresh_tokens_user_id_revoked_at", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
