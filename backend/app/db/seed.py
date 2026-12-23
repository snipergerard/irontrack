from __future__ import annotations

import asyncio
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.enums import EquipmentType, MuscleGroup, MuscleRole
from app.models.exercise import Exercise, ExerciseMuscleGroup


@dataclass(frozen=True)
class ExerciseSeedSpec:
    """Declarative specification for a global catalog exercise."""

    name: str
    equipment: EquipmentType
    is_compound: bool
    default_increment_kg: Decimal
    primary_muscle: MuscleGroup
    secondary_muscles: tuple[MuscleGroup, ...] = ()


GLOBAL_EXERCISE_CATALOG: tuple[ExerciseSeedSpec, ...] = (
    # --- Chest ---
    ExerciseSeedSpec(
        name="Barbell Bench Press",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.TRICEPS, MuscleGroup.SHOULDERS),
    ),
    ExerciseSeedSpec(
        name="Incline Dumbbell Press",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.SHOULDERS, MuscleGroup.TRICEPS),
    ),
    ExerciseSeedSpec(
        name="Weighted Chest Dip",
        equipment=EquipmentType.BODYWEIGHT,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.TRICEPS, MuscleGroup.SHOULDERS),
    ),
    ExerciseSeedSpec(
        name="Cable Chest Fly",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.SHOULDERS,),
    ),
    # --- Back & Traps ---
    ExerciseSeedSpec(
        name="Conventional Deadlift",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(
            MuscleGroup.HAMSTRINGS,
            MuscleGroup.GLUTES,
            MuscleGroup.TRAPS,
            MuscleGroup.FOREARMS,
        ),
    ),
    ExerciseSeedSpec(
        name="Barbell Bent-Over Row",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.TRAPS, MuscleGroup.FOREARMS),
    ),
    ExerciseSeedSpec(
        name="Pull-Up",
        equipment=EquipmentType.BODYWEIGHT,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.FOREARMS),
    ),
    ExerciseSeedSpec(
        name="Lat Pulldown",
        equipment=EquipmentType.CABLE,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS,),
    ),
    ExerciseSeedSpec(
        name="Seated Cable Row",
        equipment=EquipmentType.CABLE,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.TRAPS),
    ),
    ExerciseSeedSpec(
        name="Chest-Supported Dumbbell Row",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.TRAPS),
    ),
    ExerciseSeedSpec(
        name="Barbell Shrug",
        equipment=EquipmentType.BARBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.TRAPS,
        secondary_muscles=(MuscleGroup.FOREARMS,),
    ),
    # --- Shoulders ---
    ExerciseSeedSpec(
        name="Overhead Barbell Press",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.SHOULDERS,
        secondary_muscles=(MuscleGroup.TRICEPS, MuscleGroup.CORE),
    ),
    ExerciseSeedSpec(
        name="Seated Dumbbell Shoulder Press",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.SHOULDERS,
        secondary_muscles=(MuscleGroup.TRICEPS,),
    ),
    ExerciseSeedSpec(
        name="Dumbbell Lateral Raise",
        equipment=EquipmentType.DUMBBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.SHOULDERS,
    ),
    ExerciseSeedSpec(
        name="Cable Face Pull",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.SHOULDERS,
        secondary_muscles=(MuscleGroup.TRAPS, MuscleGroup.BACK),
    ),
    # --- Quads, Hamstrings, Glutes & Calves ---
    ExerciseSeedSpec(
        name="Barbell Back Squat",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.CORE),
    ),
    ExerciseSeedSpec(
        name="Front Squat",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.CORE),
    ),
    ExerciseSeedSpec(
        name="Leg Press",
        equipment=EquipmentType.MACHINE,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES,),
    ),
    ExerciseSeedSpec(
        name="Bulgarian Split Squat",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.HAMSTRINGS),
    ),
    ExerciseSeedSpec(
        name="Leg Extension",
        equipment=EquipmentType.MACHINE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.QUADS,
    ),
    ExerciseSeedSpec(
        name="Romanian Deadlift",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        primary_muscle=MuscleGroup.HAMSTRINGS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.BACK),
    ),
    ExerciseSeedSpec(
        name="Lying Leg Curl",
        equipment=EquipmentType.MACHINE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.HAMSTRINGS,
    ),
    ExerciseSeedSpec(
        name="Barbell Hip Thrust",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        primary_muscle=MuscleGroup.GLUTES,
        secondary_muscles=(MuscleGroup.HAMSTRINGS,),
    ),
    ExerciseSeedSpec(
        name="Standing Calf Raise",
        equipment=EquipmentType.MACHINE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.CALVES,
    ),
    # --- Arms (Biceps, Triceps, Forearms) ---
    ExerciseSeedSpec(
        name="Barbell Bicep Curl",
        equipment=EquipmentType.BARBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BICEPS,
        secondary_muscles=(MuscleGroup.FOREARMS,),
    ),
    ExerciseSeedSpec(
        name="Incline Dumbbell Curl",
        equipment=EquipmentType.DUMBBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.BICEPS,
    ),
    ExerciseSeedSpec(
        name="Hammer Curl",
        equipment=EquipmentType.DUMBBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.FOREARMS,
        secondary_muscles=(MuscleGroup.BICEPS,),
    ),
    ExerciseSeedSpec(
        name="Cable Tricep Pushdown",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.TRICEPS,
    ),
    ExerciseSeedSpec(
        name="Overhead Cable Tricep Extension",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.TRICEPS,
    ),
    # --- Core ---
    ExerciseSeedSpec(
        name="Hanging Leg Raise",
        equipment=EquipmentType.BODYWEIGHT,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        primary_muscle=MuscleGroup.CORE,
        secondary_muscles=(MuscleGroup.FOREARMS,),
    ),
)


@dataclass(frozen=True)
class SeedResult:
    """Summary returned after executing the idempotent exercise seed."""

    created: int
    skipped: int
    total_catalog: int


async def seed_global_exercises(session: AsyncSession) -> SeedResult:
    """Idempotently insert all global catalog exercises and muscle mappings."""
    existing_stmt = select(Exercise).where(Exercise.user_id.is_(None))
    existing_rows = (await session.execute(existing_stmt)).scalars().all()
    existing_by_lower_name: dict[str, Exercise] = {
        row.name.lower(): row for row in existing_rows
    }

    created = 0
    skipped = 0

    for spec in GLOBAL_EXERCISE_CATALOG:
        lower_name = spec.name.lower()
        if lower_name in existing_by_lower_name:
            skipped += 1
            continue

        exercise = Exercise(
            user_id=None,
            name=spec.name,
            equipment=spec.equipment.value,
            is_compound=spec.is_compound,
            default_increment_kg=spec.default_increment_kg,
        )
        session.add(exercise)
        await session.flush()

        mappings = [
            ExerciseMuscleGroup(
                exercise_id=exercise.id,
                muscle_group=spec.primary_muscle.value,
                role=MuscleRole.PRIMARY.value,
                volume_factor=Decimal("1.00"),
            )
        ]
        for secondary in spec.secondary_muscles:
            if secondary != spec.primary_muscle:
                mappings.append(
                    ExerciseMuscleGroup(
                        exercise_id=exercise.id,
                        muscle_group=secondary.value,
                        role=MuscleRole.SECONDARY.value,
                        volume_factor=Decimal("0.50"),
                    )
                )

        session.add_all(mappings)
        created += 1

    await session.commit()

    total_stmt = select(func.count()).select_from(Exercise).where(Exercise.user_id.is_(None))
    total_catalog = int((await session.execute(total_stmt)).scalar_one())
    return SeedResult(created=created, skipped=skipped, total_catalog=total_catalog)


async def _run_cli() -> None:
    async with async_session_factory() as session:
        result = await seed_global_exercises(session)
        print(
            f"Seed completed: created={result.created}, "
            f"skipped={result.skipped}, total_global_exercises={result.total_catalog}"
        )


if __name__ == "__main__":
    asyncio.run(_run_cli())
