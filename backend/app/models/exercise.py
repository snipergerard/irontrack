from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.routine import RoutineExercise
    from app.models.user import User
    from app.models.workout import WorkoutSet


class Exercise(Base):
    """Strength exercise catalog entry (global seed when user_id is NULL, or user-custom)."""

    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint(
            "equipment IN ('barbell', 'dumbbell', 'machine', 'cable', "
            "'bodyweight', 'kettlebell', 'other')",
            name="equipment_valid",
        ),
        CheckConstraint("default_increment_kg > 0", name="default_increment_positive"),
        CheckConstraint(
            "default_rest_seconds BETWEEN 30 AND 300",
            name="default_rest_seconds_range",
        ),
        Index("ix_exercises_user_id_is_compound", "user_id", "is_compound"),
        Index(
            "uq_exercises_global_lower_name",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("user_id IS NULL"),
        ),
        Index(
            "uq_exercises_user_lower_name",
            "user_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    equipment: Mapped[str] = mapped_column(String(30), nullable=False)
    is_compound: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    default_increment_kg: Mapped[Decimal] = mapped_column(
        Numeric(4, 2),
        nullable=False,
        default=Decimal("2.50"),
        server_default=text("2.50"),
    )
    form_cues: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    default_rest_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=90,
        server_default=text("90"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    owner: Mapped[User | None] = relationship(back_populates="custom_exercises")
    muscle_groups: Mapped[list[ExerciseMuscleGroup]] = relationship(
        back_populates="exercise",
        cascade="all, delete-orphan",
    )
    routine_exercises: Mapped[list[RoutineExercise]] = relationship(back_populates="exercise")
    workout_sets: Mapped[list[WorkoutSet]] = relationship(back_populates="exercise")


class ExerciseMuscleGroup(Base):
    """Normalized primary (1.00) and secondary (0.50) muscle mapping for an exercise."""

    __tablename__ = "exercise_muscle_groups"
    __table_args__ = (
        CheckConstraint(
            "muscle_group IN ('chest', 'back', 'shoulders', 'quads', 'hamstrings', 'glutes', "
            "'biceps', 'triceps', 'calves', 'core', 'forearms', 'traps')",
            name="muscle_group_valid",
        ),
        CheckConstraint("role IN ('primary', 'secondary')", name="role_valid"),
        CheckConstraint(
            "(role = 'primary' AND volume_factor = 1.00) OR "
            "(role = 'secondary' AND volume_factor = 0.50)",
            name="volume_factor_matches_role",
        ),
        Index(
            "uq_exercise_muscle_groups_single_primary",
            "exercise_id",
            unique=True,
            postgresql_where=text("role = 'primary'"),
        ),
        Index("ix_exercise_muscle_groups_muscle_group_role", "muscle_group", "role"),
    )

    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exercises.id", ondelete="CASCADE"),
        primary_key=True,
    )
    muscle_group: Mapped[str] = mapped_column(String(30), primary_key=True)
    role: Mapped[str] = mapped_column(String(15), nullable=False)
    volume_factor: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False)

    exercise: Mapped[Exercise] = relationship(back_populates="muscle_groups")
