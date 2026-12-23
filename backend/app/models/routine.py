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
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.exercise import Exercise
    from app.models.user import User
    from app.models.workout import WorkoutSession


class Routine(Base):
    """Training split or program owned by a user (e.g., Push/Pull/Legs, Upper/Lower)."""

    __tablename__ = "routines"
    __table_args__ = (Index("ix_routines_user_id_is_active", "user_id", "is_active"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="routines")
    days: Mapped[list[RoutineDay]] = relationship(
        back_populates="routine",
        cascade="all, delete-orphan",
        order_by="RoutineDay.day_order",
    )


class RoutineDay(Base):
    """Individual training day template inside a routine (e.g., Push A, Lower B)."""

    __tablename__ = "routine_days"
    __table_args__ = (
        CheckConstraint("day_order >= 1", name="day_order_positive"),
        UniqueConstraint("routine_id", "day_order", name="uq_routine_days_routine_id_day_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    routine_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("routines.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    day_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    routine: Mapped[Routine] = relationship(back_populates="days")
    exercises: Mapped[list[RoutineExercise]] = relationship(
        back_populates="routine_day",
        cascade="all, delete-orphan",
        order_by="RoutineExercise.sort_order",
    )
    workout_sessions: Mapped[list[WorkoutSession]] = relationship(back_populates="routine_day")


class RoutineExercise(Base):
    """Prescribed exercise parameters within a routine day for double progression."""

    __tablename__ = "routine_exercises"
    __table_args__ = (
        CheckConstraint("sort_order >= 1", name="sort_order_positive"),
        CheckConstraint("target_sets BETWEEN 1 AND 20", name="target_sets_range"),
        CheckConstraint("rep_range_min >= 1", name="rep_range_min_positive"),
        CheckConstraint("rep_range_max >= rep_range_min", name="rep_range_max_gte_min"),
        CheckConstraint(
            "target_rpe IS NULL OR (target_rpe >= 5.0 AND target_rpe <= 10.0)",
            name="target_rpe_range",
        ),
        CheckConstraint("rest_seconds BETWEEN 15 AND 600", name="rest_seconds_range"),
        CheckConstraint("progression_increment_kg > 0", name="progression_increment_positive"),
        Index("ix_routine_exercises_day_sort", "routine_day_id", "sort_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    routine_day_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("routine_days.id", ondelete="CASCADE"),
        nullable=False,
    )
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exercises.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    target_sets: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rep_range_min: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rep_range_max: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    target_rpe: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True)
    rest_seconds: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=120,
        server_default=text("120"),
    )
    progression_increment_kg: Mapped[Decimal] = mapped_column(
        Numeric(4, 2),
        nullable=False,
        default=Decimal("2.50"),
        server_default=text("2.50"),
    )

    routine_day: Mapped[RoutineDay] = relationship(back_populates="exercises")
    exercise: Mapped[Exercise] = relationship(back_populates="routine_exercises")
