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
    """Declarative specification for a global catalog exercise with coaching guidance."""

    name: str
    equipment: EquipmentType
    is_compound: bool
    default_increment_kg: Decimal
    default_rest_seconds: int
    form_cues: tuple[str, ...]
    primary_muscle: MuscleGroup
    secondary_muscles: tuple[MuscleGroup, ...] = ()


GLOBAL_EXERCISE_CATALOG: tuple[ExerciseSeedSpec, ...] = (
    # --- Chest ---
    ExerciseSeedSpec(
        name="Barbell Bench Press",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=180,
        form_cues=(
            "Retract and depress shoulder blades firmly into the bench before unracking.",
            "Keep feet planted flat and maintain subtle leg drive without lifting your hips.",
            "Lower the bar with control to mid-to-lower sternum with elbows tucked ~45 degrees.",
            "Press up and slightly back toward the rack while keeping wrists stacked over elbows.",
        ),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.TRICEPS, MuscleGroup.SHOULDERS),
    ),
    ExerciseSeedSpec(
        name="Incline Dumbbell Press",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=150,
        form_cues=(
            "Set the bench to 30 degrees to emphasize upper chest without overloading front delts.",
            "Keep shoulder blades pinned back and chest proud throughout the full range.",
            "Lower dumbbells deep until you feel a controlled upper-chest stretch.",
            "Press smoothly upward without clanking the dumbbells together at lockout.",
        ),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.SHOULDERS, MuscleGroup.TRICEPS),
    ),
    ExerciseSeedSpec(
        name="Weighted Chest Dip",
        equipment=EquipmentType.BODYWEIGHT,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=150,
        form_cues=(
            "Lean your torso forward 20-30 degrees to shift emphasis onto the lower chest.",
            "Depress shoulders away from your ears before initiating the descent.",
            "Lower under control until shoulders reach slightly below elbow level.",
            "Drive smoothly to just shy of hard lockout while maintaining forward lean.",
        ),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.TRICEPS, MuscleGroup.SHOULDERS),
    ),
    ExerciseSeedSpec(
        name="Cable Chest Fly",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Step forward into a staggered stance with torso braced and chest tall.",
            "Maintain a slight, fixed bend in the elbows throughout the entire arc.",
            "Sweep hands together in front of your sternum and squeeze the pecs for 1 second.",
            "Control the eccentric back to a comfortable stretch without letting shoulders roll.",
        ),
        primary_muscle=MuscleGroup.CHEST,
        secondary_muscles=(MuscleGroup.SHOULDERS,),
    ),
    # --- Back & Traps ---
    ExerciseSeedSpec(
        name="Conventional Deadlift",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        default_rest_seconds=180,
        form_cues=(
            "Set midfoot directly under the barbell and hinge until shins lightly touch the bar.",
            "Brace your core 360 degrees and pull the slack out of the bar by engaging lats.",
            "Push the floor away with your legs while keeping the bar dragging close to shins.",
            "Lock out by driving hips through cleanly without hyperextending the lower back.",
        ),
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
        default_rest_seconds=150,
        form_cues=(
            "Hinge at the hips to roughly a 45-degree torso angle with a neutral braced spine.",
            "Pull elbows back toward your hips to row the bar into your lower abdomen.",
            "Pause briefly at the top while squeezing shoulder blades together.",
            "Lower the bar under control without jerking your torso upright for momentum.",
        ),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.TRAPS, MuscleGroup.FOREARMS),
    ),
    ExerciseSeedSpec(
        name="Pull-Up",
        equipment=EquipmentType.BODYWEIGHT,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=150,
        form_cues=(
            "Start from a controlled active hang with shoulders depressed and core braced.",
            "Initiate the pull by driving elbows down toward your ribcage.",
            "Bring upper chest toward the bar without kipping or swinging your legs.",
            "Lower slowly all the way to full elbow extension on every rep.",
        ),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.FOREARMS),
    ),
    ExerciseSeedSpec(
        name="Lat Pulldown",
        equipment=EquipmentType.CABLE,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=120,
        form_cues=(
            "Lock thighs firmly under the pad and maintain a slight 10-15 degree torso lean.",
            "Lead with your elbows downward rather than pulling with your wrists.",
            "Pull the bar cleanly to upper chest height while squeezing the lats.",
            "Control the return upward until arms reach a full overhead stretch.",
        ),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS,),
    ),
    ExerciseSeedSpec(
        name="Seated Cable Row",
        equipment=EquipmentType.CABLE,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=120,
        form_cues=(
            "Sit tall with knees slightly bent and spine neutral throughout the set.",
            "Allow shoulders to protract slightly forward at the start for a full lat stretch.",
            "Drive elbows straight back along your sides and pull handle to your navel.",
            "Avoid excessive backward leaning at the top of each repetition.",
        ),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.TRAPS),
    ),
    ExerciseSeedSpec(
        name="Chest-Supported Dumbbell Row",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=120,
        form_cues=(
            "Press your chest firmly into the incline pad to eliminate lower-back momentum.",
            "Let dumbbells hang straight down to stretch the upper back at the bottom.",
            "Row dumbbells toward your hips while squeezing shoulder blades cleanly.",
            "Lower slowly over 2 seconds to maximize tension on the lats and rhomboids.",
        ),
        primary_muscle=MuscleGroup.BACK,
        secondary_muscles=(MuscleGroup.BICEPS, MuscleGroup.TRAPS),
    ),
    ExerciseSeedSpec(
        name="Barbell Shrug",
        equipment=EquipmentType.BARBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Stand tall with arms straight and grip just outside thigh width.",
            "Elevate shoulders straight up toward your ears without rolling them.",
            "Hold the peak contraction for a full second at the top.",
            "Lower smoothly until traps reach a complete stretch.",
        ),
        primary_muscle=MuscleGroup.TRAPS,
        secondary_muscles=(MuscleGroup.FOREARMS,),
    ),
    # --- Shoulders ---
    ExerciseSeedSpec(
        name="Overhead Barbell Press",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=180,
        form_cues=(
            "Grip just outside shoulder width with forearms vertical and wrists neutral.",
            "Squeeze glutes and brace your abs hard to prevent lower-back arching.",
            "Tuck chin slightly to press the bar in a straight vertical path past your face.",
            "Push head slightly forward once the bar clears your forehead to lock out overhead.",
        ),
        primary_muscle=MuscleGroup.SHOULDERS,
        secondary_muscles=(MuscleGroup.TRICEPS, MuscleGroup.CORE),
    ),
    ExerciseSeedSpec(
        name="Seated Dumbbell Shoulder Press",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=120,
        form_cues=(
            "Set the bench slightly shy of vertical (75-85 degrees) for clean shoulder mechanics.",
            "Position elbows slightly forward in the scapular plane instead of flaring out.",
            "Press smoothly overhead without slamming the dumbbells together.",
            "Lower under control until dumbbells reach ear-to-shoulder height.",
        ),
        primary_muscle=MuscleGroup.SHOULDERS,
        secondary_muscles=(MuscleGroup.TRICEPS,),
    ),
    ExerciseSeedSpec(
        name="Dumbbell Lateral Raise",
        equipment=EquipmentType.DUMBBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=60,
        form_cues=(
            "Keep a soft bend in the elbows and raise arms slightly forward in the scapular plane.",
            "Lead the movement with your elbows rather than swinging with your hips.",
            "Stop at shoulder height with palms facing down to keep tension on the side delts.",
            "Control the lowering phase slowly to avoid bouncing at the bottom.",
        ),
        primary_muscle=MuscleGroup.SHOULDERS,
    ),
    ExerciseSeedSpec(
        name="Cable Face Pull",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=60,
        form_cues=(
            "Set the rope attachment at upper-chest to eye level and step back with tension.",
            "Pull the rope toward your forehead while externally rotating thumbs backward.",
            "Keep elbows high and squeeze rear delts and mid-traps for 1 second.",
            "Return smoothly under control without letting the weight stack slam.",
        ),
        primary_muscle=MuscleGroup.SHOULDERS,
        secondary_muscles=(MuscleGroup.TRAPS, MuscleGroup.BACK),
    ),
    # --- Quads, Hamstrings, Glutes & Calves ---
    ExerciseSeedSpec(
        name="Barbell Back Squat",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        default_rest_seconds=180,
        form_cues=(
            "Create a tight upper-back shelf and pull elbows down to lock the bar in place.",
            "Take a deep diaphragmatic breath and brace your core before every rep.",
            "Descend under control with knees tracking smoothly over toes to at least parallel.",
            "Drive upward evenly through midfoot while keeping chest and hips rising together.",
        ),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.CORE),
    ),
    ExerciseSeedSpec(
        name="Front Squat",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        default_rest_seconds=180,
        form_cues=(
            "Rest the bar firmly across front delts with elbows driven high throughout the lift.",
            "Maintain an upright torso and braced upper back to prevent forward collapse.",
            "Squat deep with knees traveling forward over toes for maximum quad stimulus.",
            "Drive elbows up as you stand to keep the bar centered over midfoot.",
        ),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.CORE),
    ),
    ExerciseSeedSpec(
        name="Leg Press",
        equipment=EquipmentType.MACHINE,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        default_rest_seconds=150,
        form_cues=(
            "Place feet shoulder-width on the lower-to-mid sled for greater knee flexion.",
            "Keep lower back and glutes glued to the seat pad at the bottom of every rep.",
            "Lower the sled slowly until knees approach chest without rounding the pelvis.",
            "Press smoothly without aggressively snapping knees into full hyperextension.",
        ),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES,),
    ),
    ExerciseSeedSpec(
        name="Bulgarian Split Squat",
        equipment=EquipmentType.DUMBBELL,
        is_compound=True,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=120,
        form_cues=(
            "Elevate your rear laces comfortably on a bench and keep 80%+ load on the front leg.",
            "Drop hips down and slightly back while keeping front knee aligned with toes.",
            "Keep torso tall for quad bias or lean slightly forward to recruit more glute.",
            "Drive through the entire front foot to stand smoothly without hopping.",
        ),
        primary_muscle=MuscleGroup.QUADS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.HAMSTRINGS),
    ),
    ExerciseSeedSpec(
        name="Leg Extension",
        equipment=EquipmentType.MACHINE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Align your knee joint directly with the machine's pivot axis.",
            "Grip the side handles to anchor hips firmly into the seat.",
            "Extend smoothly to full knee lockout and squeeze the quads for 1 second.",
            "Lower slowly over 2-3 seconds into a deep stretch without letting plates crash.",
        ),
        primary_muscle=MuscleGroup.QUADS,
    ),
    ExerciseSeedSpec(
        name="Romanian Deadlift",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        default_rest_seconds=180,
        form_cues=(
            "Unlock knees slightly and hold that exact knee angle throughout the entire set.",
            "Push hips straight backward while shaving the bar closely along thighs and shins.",
            "Stop the descent as soon as hips cease moving back and hamstrings feel taut.",
            "Drive hips forward to stand tall while keeping lats engaged and spine neutral.",
        ),
        primary_muscle=MuscleGroup.HAMSTRINGS,
        secondary_muscles=(MuscleGroup.GLUTES, MuscleGroup.BACK),
    ),
    ExerciseSeedSpec(
        name="Lying Leg Curl",
        equipment=EquipmentType.MACHINE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Position the ankle pad just above your heels with knees clear of the bench edge.",
            "Press hips down firmly into the pad so your lower back never arches during reps.",
            "Curl smoothly until pads approach glutes and pause briefly at peak contraction.",
            "Control the eccentric all the way down to near-full leg extension.",
        ),
        primary_muscle=MuscleGroup.HAMSTRINGS,
    ),
    ExerciseSeedSpec(
        name="Barbell Hip Thrust",
        equipment=EquipmentType.BARBELL,
        is_compound=True,
        default_increment_kg=Decimal("5.00"),
        default_rest_seconds=150,
        form_cues=(
            "Position shoulder blades across the bench edge with shins vertical at lockout.",
            "Keep chin slightly tucked and ribs down to avoid hyperextending the lumbar spine.",
            "Drive through heels to achieve full hip extension and squeeze glutes hard for 1s.",
            "Lower hips under control while maintaining posterior pelvic tilt at the top.",
        ),
        primary_muscle=MuscleGroup.GLUTES,
        secondary_muscles=(MuscleGroup.HAMSTRINGS,),
    ),
    ExerciseSeedSpec(
        name="Standing Calf Raise",
        equipment=EquipmentType.MACHINE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=60,
        form_cues=(
            "Stand with balls of your feet firmly on the platform and knees straight but soft.",
            "Lower heels all the way into a deep stretch and pause 1-2 seconds at the bottom.",
            "Drive straight up onto your big toes without bouncing out of the stretch.",
            "Squeeze calves at peak plantar flexion before starting the next controlled descent.",
        ),
        primary_muscle=MuscleGroup.CALVES,
    ),
    # --- Arms (Biceps, Triceps, Forearms) ---
    ExerciseSeedSpec(
        name="Barbell Bicep Curl",
        equipment=EquipmentType.BARBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Pin elbows close to your torso and avoid swinging your lower back for momentum.",
            "Curl smoothly with wrists neutral until forearms reach peak bicep contraction.",
            "Lower the bar slowly over 2 seconds to full elbow extension.",
        ),
        primary_muscle=MuscleGroup.BICEPS,
        secondary_muscles=(MuscleGroup.FOREARMS,),
    ),
    ExerciseSeedSpec(
        name="Incline Dumbbell Curl",
        equipment=EquipmentType.DUMBBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Set bench to 45-60 degrees and let arms hang straight behind your torso.",
            "Keep upper arms stationary so elbows stay behind the midline during the curl.",
            "Supinate palms fully at the top and lower all the way into a long-head stretch.",
        ),
        primary_muscle=MuscleGroup.BICEPS,
    ),
    ExerciseSeedSpec(
        name="Hammer Curl",
        equipment=EquipmentType.DUMBBELL,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=60,
        form_cues=(
            "Maintain a neutral thumbs-up grip throughout the entire range of motion.",
            "Keep elbows tucked tightly by your sides without shrugging your shoulders.",
            "Control the lowering phase cleanly to load the brachialis and forearms.",
        ),
        primary_muscle=MuscleGroup.FOREARMS,
        secondary_muscles=(MuscleGroup.BICEPS,),
    ),
    ExerciseSeedSpec(
        name="Cable Tricep Pushdown",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=60,
        form_cues=(
            "Pin elbows slightly in front of your ribs and keep upper arms completely locked.",
            "Extend forearms smoothly to full lockout and squeeze the triceps for 1 second.",
            "Control the bar or rope back up past 90 degrees without letting shoulders roll.",
        ),
        primary_muscle=MuscleGroup.TRICEPS,
    ),
    ExerciseSeedSpec(
        name="Overhead Cable Tricep Extension",
        equipment=EquipmentType.CABLE,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Face away from the pulley in a staggered stance with torso braced forward.",
            "Keep elbows pointed forward and high to maximally stretch the tricep long head.",
            "Extend smoothly to full lockout and control the deep stretch behind your head.",
        ),
        primary_muscle=MuscleGroup.TRICEPS,
    ),
    # --- Core ---
    ExerciseSeedSpec(
        name="Hanging Leg Raise",
        equipment=EquipmentType.BODYWEIGHT,
        is_compound=False,
        default_increment_kg=Decimal("2.50"),
        default_rest_seconds=75,
        form_cues=(
            "Hang with shoulders active and eliminate body swing before starting each rep.",
            "Curl your pelvis upward toward your ribcage instead of swinging with hip flexors.",
            "Lower legs slowly under full abdominal control without dropping into momentum.",
        ),
        primary_muscle=MuscleGroup.CORE,
        secondary_muscles=(MuscleGroup.FOREARMS,),
    ),
)


@dataclass(frozen=True)
class SeedResult:
    """Summary returned after executing the idempotent exercise seed."""

    created: int
    updated: int
    skipped: int
    total_catalog: int


async def seed_global_exercises(session: AsyncSession) -> SeedResult:
    """Idempotently insert or update global catalog exercises, muscles, cues, and rest defaults."""
    existing_stmt = select(Exercise).where(Exercise.user_id.is_(None))
    existing_rows = (await session.execute(existing_stmt)).scalars().all()
    existing_by_lower_name: dict[str, Exercise] = {
        row.name.lower(): row for row in existing_rows
    }

    created = 0
    updated = 0
    skipped = 0

    for spec in GLOBAL_EXERCISE_CATALOG:
        lower_name = spec.name.lower()
        existing = existing_by_lower_name.get(lower_name)
        desired_cues = list(spec.form_cues)

        if existing is not None:
            changed = False
            if not existing.form_cues or existing.form_cues != desired_cues:
                existing.form_cues = desired_cues
                changed = True
            if existing.default_rest_seconds != spec.default_rest_seconds:
                existing.default_rest_seconds = spec.default_rest_seconds
                changed = True

            if changed:
                updated += 1
            else:
                skipped += 1
            continue

        exercise = Exercise(
            user_id=None,
            name=spec.name,
            equipment=spec.equipment.value,
            is_compound=spec.is_compound,
            default_increment_kg=spec.default_increment_kg,
            form_cues=desired_cues,
            default_rest_seconds=spec.default_rest_seconds,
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
    return SeedResult(
        created=created,
        updated=updated,
        skipped=skipped,
        total_catalog=total_catalog,
    )


async def _run_cli() -> None:
    async with async_session_factory() as session:
        result = await seed_global_exercises(session)
        print(
            f"Seed completed: created={result.created}, updated={result.updated}, "
            f"skipped={result.skipped}, total_global_exercises={result.total_catalog}"
        )


if __name__ == "__main__":
    asyncio.run(_run_cli())
