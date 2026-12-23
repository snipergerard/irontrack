from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.enums import EquipmentType, MuscleGroup, MuscleRole, SetType
from app.models.exercise import Exercise, ExerciseMuscleGroup
from app.models.user import User
from app.models.workout import WorkoutSession, WorkoutSet


async def test_exercise_muscle_group_enforces_single_primary_and_volume_factors(
    db_session: AsyncSession,
) -> None:
    bench = Exercise(
        name="Barbell Bench Press",
        equipment=EquipmentType.BARBELL.value,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
    )
    db_session.add(bench)
    await db_session.flush()

    db_session.add_all(
        [
            ExerciseMuscleGroup(
                exercise_id=bench.id,
                muscle_group=MuscleGroup.CHEST.value,
                role=MuscleRole.PRIMARY.value,
                volume_factor=Decimal("1.00"),
            ),
            ExerciseMuscleGroup(
                exercise_id=bench.id,
                muscle_group=MuscleGroup.TRICEPS.value,
                role=MuscleRole.SECONDARY.value,
                volume_factor=Decimal("0.50"),
            ),
            ExerciseMuscleGroup(
                exercise_id=bench.id,
                muscle_group=MuscleGroup.SHOULDERS.value,
                role=MuscleRole.SECONDARY.value,
                volume_factor=Decimal("0.50"),
            ),
        ]
    )
    await db_session.commit()

    # Adding a second primary muscle to the same exercise must violate the partial unique index
    db_session.add(
        ExerciseMuscleGroup(
            exercise_id=bench.id,
            muscle_group=MuscleGroup.BACK.value,
            role=MuscleRole.PRIMARY.value,
            volume_factor=Decimal("1.00"),
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Mismatched role/volume_factor (primary with 0.50) must violate the CHECK constraint
    squat = Exercise(
        name="Barbell Back Squat",
        equipment=EquipmentType.BARBELL.value,
        is_compound=True,
    )
    db_session.add(squat)
    await db_session.flush()
    db_session.add(
        ExerciseMuscleGroup(
            exercise_id=squat.id,
            muscle_group=MuscleGroup.QUADS.value,
            role=MuscleRole.PRIMARY.value,
            volume_factor=Decimal("0.50"),
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_workout_set_supports_required_set_types_and_rejects_invalid(
    db_session: AsyncSession,
) -> None:
    user = User(
        email="constraints@irontrack.io",
        password_hash=hash_password("ConstraintPass!1"),
        display_name="Constraint User",
    )
    exercise = Exercise(
        name="Deadlift",
        equipment=EquipmentType.BARBELL.value,
        is_compound=True,
    )
    db_session.add_all([user, exercise])
    await db_session.flush()

    session = WorkoutSession(user_id=user.id, title="Pull Day")
    db_session.add(session)
    await db_session.flush()

    for idx, set_type in enumerate(
        [SetType.WARMUP, SetType.WORKING, SetType.DROPSET, SetType.FAILURE],
        start=1,
    ):
        db_session.add(
            WorkoutSet(
                session_id=session.id,
                exercise_id=exercise.id,
                set_order=idx,
                set_type=set_type.value,
                weight_kg=Decimal("100.00"),
                reps=5,
                rpe=Decimal("8.0"),
                estimated_1rm=Decimal("116.67"),
            )
        )
    await db_session.commit()

    db_session.add(
        WorkoutSet(
            session_id=session.id,
            exercise_id=exercise.id,
            set_order=5,
            set_type="invalid_type",
            weight_kg=Decimal("100.00"),
            reps=5,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()
