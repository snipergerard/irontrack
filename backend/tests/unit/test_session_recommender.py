import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.domain.progression import ProgressionAction
from app.domain.session_recommender import (
    RecommenderExercise,
    RecommenderSession,
    RecommenderSet,
    recommend_session,
)
from app.domain.volume import MuscleContribution
from app.models.enums import EquipmentType, MuscleGroup, SetType


def _make_exercise(
    name: str,
    primary: MuscleGroup,
    *,
    is_compound: bool,
    equipment: EquipmentType = EquipmentType.BARBELL,
    rest_seconds: int = 180,
    secondary: tuple[MuscleGroup, ...] = (),
    increment: Decimal = Decimal("2.50"),
) -> RecommenderExercise:
    contributions = [MuscleContribution(primary, Decimal("1.00"))] + [
        MuscleContribution(m, Decimal("0.50")) for m in secondary
    ]
    return RecommenderExercise(
        id=uuid.uuid4(),
        name=name,
        equipment=equipment,
        is_compound=is_compound,
        primary_muscle=primary,
        secondary_muscles=secondary,
        contributions=tuple(contributions),
        default_increment_kg=increment,
        default_rest_seconds=rest_seconds,
        form_cues=("Brace core.", "Control eccentric.", "Lock out cleanly."),
    )


def _sample_catalog() -> dict[str, RecommenderExercise]:
    return {
        "bench": _make_exercise(
            "Barbell Bench Press",
            MuscleGroup.CHEST,
            is_compound=True,
            rest_seconds=180,
            secondary=(MuscleGroup.TRICEPS, MuscleGroup.SHOULDERS),
        ),
        "incline_db": _make_exercise(
            "Incline Dumbbell Press",
            MuscleGroup.CHEST,
            is_compound=True,
            equipment=EquipmentType.DUMBBELL,
            rest_seconds=150,
            secondary=(MuscleGroup.TRICEPS,),
        ),
        "cable_fly": _make_exercise(
            "Cable Chest Fly",
            MuscleGroup.CHEST,
            is_compound=False,
            equipment=EquipmentType.CABLE,
            rest_seconds=75,
        ),
        "row": _make_exercise(
            "Barbell Bent-Over Row",
            MuscleGroup.BACK,
            is_compound=True,
            rest_seconds=150,
            secondary=(MuscleGroup.BICEPS,),
        ),
        "pullup": _make_exercise(
            "Pull-Up",
            MuscleGroup.BACK,
            is_compound=True,
            equipment=EquipmentType.BODYWEIGHT,
            rest_seconds=150,
            secondary=(MuscleGroup.BICEPS,),
        ),
        "squat": _make_exercise(
            "Barbell Back Squat",
            MuscleGroup.QUADS,
            is_compound=True,
            rest_seconds=180,
            secondary=(MuscleGroup.GLUTES,),
            increment=Decimal("5.00"),
        ),
        "leg_ext": _make_exercise(
            "Leg Extension",
            MuscleGroup.QUADS,
            is_compound=False,
            equipment=EquipmentType.MACHINE,
            rest_seconds=75,
        ),
        "curl": _make_exercise(
            "Barbell Bicep Curl",
            MuscleGroup.BICEPS,
            is_compound=False,
            rest_seconds=75,
        ),
    }


def test_cold_start_recommends_balanced_starter_session_and_technique_warmup() -> None:
    catalog = list(_sample_catalog().values())
    now = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)

    plan = recommend_session(
        now=now,
        available_minutes=45,
        weekly_set_target=Decimal("12.0"),
        include_secondary=True,
        catalog=catalog,
        completed_sessions=[],
    )

    assert plan.is_cold_start is True
    assert plan.recovery_warning is None
    assert plan.estimated_duration_minutes <= 45
    assert len(plan.exercises) >= 2
    assert plan.exercises[0].is_compound is True
    assert plan.exercises[0].progression_action == ProgressionAction.INSUFFICIENT_DATA
    assert len(plan.exercises[0].form_cues) == 3
    assert plan.warmup_protocol.target_exercise_id == plan.exercises[0].exercise_id
    assert len(plan.warmup_protocol.ramp_up_sets) == 2
    assert all(step.weight_kg is None for step in plan.warmup_protocol.ramp_up_sets)
    assert "Cold start" in plan.rationale


def test_48h_recovery_filter_and_weekly_deficit_prioritization() -> None:
    ex = _sample_catalog()
    now = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)  # Thursday

    # Chest trained 20h ago (fatigued < 48h -> must NOT be chosen over recovered muscles)
    # Back trained 60h ago with 6 effective sets this week (deficit = 6)
    # Quads trained 52h ago with 2 effective sets this week (deficit = 10 -> higher deficit!)
    sessions = [
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(hours=60),
            completed_at=now - timedelta(hours=59),
            sets=tuple(
                RecommenderSet(ex["row"].id, SetType.WORKING, Decimal("80.00"), 8, Decimal("8.0"))
                for _ in range(6)
            ),
        ),
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(hours=52),
            completed_at=now - timedelta(hours=51),
            sets=tuple(
                RecommenderSet(
                    ex["squat"].id,
                    SetType.WORKING,
                    Decimal("120.00"),
                    6,
                    Decimal("8.0"),
                )
                for _ in range(2)
            ),
        ),
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(hours=20),
            completed_at=now - timedelta(hours=19),
            sets=(
                RecommenderSet(
                    ex["bench"].id,
                    SetType.WORKING,
                    Decimal("90.00"),
                    8,
                    Decimal("8.0"),
                ),
            ),
        ),
    ]

    # Restrict catalog to Chest, Back, Quads so priority ordering is unmistakable
    scoped_catalog = [ex["bench"], ex["row"], ex["pullup"], ex["squat"], ex["leg_ext"]]
    plan = recommend_session(
        now=now,
        available_minutes=30,  # Picks top 2 recovered muscles
        weekly_set_target=Decimal("12.0"),
        include_secondary=True,
        catalog=scoped_catalog,
        completed_sessions=sessions,
    )

    selected = [st.muscle_group for st in plan.selected_muscle_groups]
    assert MuscleGroup.CHEST not in selected
    assert selected == [MuscleGroup.QUADS, MuscleGroup.BACK]
    assert plan.recovery_warning is None


def test_all_muscles_fatigued_under_48h_sets_recovery_warning_and_returns_plan() -> None:
    ex = _sample_catalog()
    now = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)
    scoped_catalog = [ex["bench"], ex["row"]]

    sessions = [
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(hours=36),
            completed_at=now - timedelta(hours=35),
            sets=(
                RecommenderSet(ex["row"].id, SetType.WORKING, Decimal("80.00"), 8, Decimal("8.0")),
            ),
        ),
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(hours=10),
            completed_at=now - timedelta(hours=9),
            sets=(
                RecommenderSet(
                    ex["bench"].id,
                    SetType.WORKING,
                    Decimal("90.00"),
                    8,
                    Decimal("8.0"),
                ),
            ),
        ),
    ]

    plan = recommend_session(
        now=now,
        available_minutes=45,
        weekly_set_target=Decimal("12.0"),
        include_secondary=True,
        catalog=scoped_catalog,
        completed_sessions=sessions,
    )

    assert plan.recovery_warning is not None
    assert "48 hours" in plan.recovery_warning
    assert len(plan.exercises) >= 1
    # Back (35h rested) must be prioritized before Chest (9h rested)
    assert plan.selected_muscle_groups[0].muscle_group == MuscleGroup.BACK


def test_short_vs_long_time_budget_and_compounds_first_ordering() -> None:
    catalog = list(_sample_catalog().values())
    now = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)

    short_plan = recommend_session(
        now=now,
        available_minutes=25,
        weekly_set_target=Decimal("12.0"),
        include_secondary=True,
        catalog=catalog,
        completed_sessions=[],
    )
    assert short_plan.estimated_duration_minutes <= 25
    assert len(short_plan.exercises) <= 2
    assert all(item.is_compound for item in short_plan.exercises)

    long_plan = recommend_session(
        now=now,
        available_minutes=75,
        weekly_set_target=Decimal("12.0"),
        include_secondary=True,
        catalog=catalog,
        completed_sessions=[],
    )
    assert long_plan.estimated_duration_minutes <= 75
    assert len(long_plan.exercises) > len(short_plan.exercises)
    assert any(not item.is_compound for item in long_plan.exercises)

    # Strict ordering: all compounds precede all isolations
    compound_flags = [item.is_compound for item in long_plan.exercises]
    assert compound_flags == sorted(compound_flags, reverse=True)


def test_progression_stagnation_deload_and_warmup_2_5kg_plate_rounding() -> None:
    ex = _sample_catalog()
    now = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)

    # Bench Press: hits top of 5-8 range (8 reps @ RPE 7.5) with 100 kg -> recommends 102.50 kg
    # Back Squat: plateaus for 3 consecutive active weeks (120x5 -> 120x5 -> 117.5x5) -> deload!
    # Also test variety: only include bench + squat so both are selected deterministically
    scoped_catalog = [ex["bench"], ex["squat"]]
    sessions = [
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(days=20),
            completed_at=now - timedelta(days=20) + timedelta(hours=1),
            sets=(
                RecommenderSet(
                    ex["squat"].id,
                    SetType.WORKING,
                    Decimal("120.00"),
                    5,
                    Decimal("8.5"),
                ),
            ),
        ),
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(days=13),
            completed_at=now - timedelta(days=13) + timedelta(hours=1),
            sets=(
                RecommenderSet(
                    ex["squat"].id,
                    SetType.WORKING,
                    Decimal("120.00"),
                    5,
                    Decimal("9.0"),
                ),
            ),
        ),
        RecommenderSession(
            session_id=uuid.uuid4(),
            started_at=now - timedelta(days=5),
            completed_at=now - timedelta(days=5) + timedelta(hours=1),
            sets=(
                RecommenderSet(
                    ex["squat"].id,
                    SetType.WORKING,
                    Decimal("117.50"),
                    5,
                    Decimal("9.0"),
                ),
                RecommenderSet(
                    ex["bench"].id,
                    SetType.WORKING,
                    Decimal("100.00"),
                    8,
                    Decimal("7.5"),
                ),
                RecommenderSet(
                    ex["bench"].id,
                    SetType.WORKING,
                    Decimal("100.00"),
                    8,
                    Decimal("7.5"),
                ),
            ),
        ),
    ]

    plan = recommend_session(
        now=now,
        available_minutes=50,
        weekly_set_target=Decimal("12.0"),
        include_secondary=True,
        catalog=scoped_catalog,
        completed_sessions=sessions,
        focus_muscles=[MuscleGroup.CHEST, MuscleGroup.QUADS],
    )

    by_id = {item.exercise_id: item for item in plan.exercises}
    bench_plan = by_id[ex["bench"].id]
    squat_plan = by_id[ex["squat"].id]

    assert bench_plan.progression_action == ProgressionAction.INCREASE_WEIGHT
    assert bench_plan.recommended_weight_kg == Decimal("102.50")
    assert bench_plan.deload_applied is False

    assert squat_plan.deload_applied is True
    assert squat_plan.deload_note is not None
    assert squat_plan.target_rpe == Decimal("7.0")
    assert squat_plan.recommended_weight_kg is not None
    assert squat_plan.recommended_weight_kg < Decimal("117.50")
    assert squat_plan.recommended_weight_kg % Decimal("2.50") == Decimal("0.00")

    # Warmup protocol anchored on first compound (Bench @ 102.50 kg -> 50%/70%/85% rounded to 2.5)
    assert plan.warmup_protocol.target_exercise_id == ex["bench"].id
    assert len(plan.warmup_protocol.ramp_up_sets) == 3
    for step in plan.warmup_protocol.ramp_up_sets:
        assert step.weight_kg is not None
        assert step.weight_kg % Decimal("2.50") == Decimal("0.00")
    assert plan.warmup_protocol.ramp_up_sets[0].weight_kg == Decimal("52.50")
    assert plan.warmup_protocol.ramp_up_sets[1].weight_kg == Decimal("72.50")
    assert plan.warmup_protocol.ramp_up_sets[2].weight_kg == Decimal("87.50")
