from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    desc,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SetType

if TYPE_CHECKING:
    from app.models.exercise import Exercise
    from app.models.routine import RoutineDay
    from app.models.user import User


class WorkoutSession(Base):
    """Logged gym workout session, optionally instantiated from a routine day."""

    __tablename__ = "workout_sessions"
    __table_args__ = (
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="completed_after_started",
        ),
        Index("ix_workout_sessions_user_started_at", "user_id", desc("started_at")),
        Index("ix_workout_sessions_user_completed_at", "user_id", desc("completed_at")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    routine_day_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("routine_days.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="workout_sessions")
    routine_day: Mapped[RoutineDay | None] = relationship(back_populates="workout_sessions")
    sets: Mapped[list[WorkoutSet]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="WorkoutSet.set_order",
    )


class WorkoutSet(Base):
    """Individual performed set with weight, reps, RPE (canonical for RPE/RIR), and Epley e1RM."""

    __tablename__ = "workout_sets"
    __table_args__ = (
        CheckConstraint("set_order >= 1", name="set_order_positive"),
        CheckConstraint(
            "set_type IN ('warmup', 'working', 'dropset', 'failure')",
            name="set_type_valid",
        ),
        CheckConstraint("weight_kg >= 0", name="weight_non_negative"),
        CheckConstraint("reps BETWEEN 0 AND 100", name="reps_range"),
        CheckConstraint(
            "rpe IS NULL OR (rpe >= 1.0 AND rpe <= 10.0)",
            name="rpe_range",
        ),
        CheckConstraint("estimated_1rm >= 0", name="estimated_1rm_non_negative"),
        Index(
            "ix_workout_sets_session_exercise_order",
            "session_id",
            "exercise_id",
            "set_order",
        ),
        Index("ix_workout_sets_exercise_session", "exercise_id", "session_id"),
        Index("ix_workout_sets_exercise_created_at", "exercise_id", desc("created_at")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workout_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exercises.id", ondelete="RESTRICT"),
        nullable=False,
    )
    set_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    set_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=SetType.WORKING.value,
        server_default=SetType.WORKING.value,
    )
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    reps: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rpe: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True)
    estimated_1rm: Mapped[Decimal] = mapped_column(
        Numeric(6, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0.00"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    session: Mapped[WorkoutSession] = relationship(back_populates="sets")
    exercise: Mapped[Exercise] = relationship(back_populates="workout_sets")
