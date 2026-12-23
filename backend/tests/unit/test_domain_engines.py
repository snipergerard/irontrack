import uuid
from datetime import date
from decimal import Decimal

from app.domain.bodyweight import BodyweightEntry, compute_bodyweight_trend
from app.domain.epley import calculate_epley_1rm, normalize_rpe
from app.domain.progression import (
    ProgressionAction,
    SessionPerformance,
    SetPerformance,
    recommend_double_progression,
)
from app.domain.stagnation import SessionE1RMPoint, detect_stagnation
from app.domain.volume import (
    MuscleContribution,
    VolumeSetInput,
    compute_weekly_effective_volume,
)
from app.models.enums import MuscleGroup, SetType


# ==============================================================================
# Epley 1RM & RIR/RPE Normalization Tests
# ==============================================================================
def test_epley_1rm_standard_and_edge_cases() -> None:
    # Standard formula: 100 * (1 + 5/30) = 116.67
    assert calculate_epley_1rm(Decimal("100.00"), 5, SetType.WORKING) == Decimal("116.67")
    assert calculate_epley_1rm(Decimal("80.00"), 10, SetType.FAILURE) == Decimal("106.67")

    # Edge case: 1 rep must return exact weight without 1 + 1/30 inflation
    assert calculate_epley_1rm(Decimal("140.00"), 1, SetType.WORKING) == Decimal("140.00")

    # Edge case: warmup sets are strictly excluded
    assert calculate_epley_1rm(Decimal("100.00"), 8, SetType.WARMUP) == Decimal("0.00")

    # Edge case: bodyweight (0 kg) or 0 reps handled gracefully without error
    assert calculate_epley_1rm(Decimal("0.00"), 12, SetType.WORKING) == Decimal("0.00")
    assert calculate_epley_1rm(Decimal("80.00"), 0, SetType.WORKING) == Decimal("0.00")


def test_normalize_rpe_from_rpe_or_rir() -> None:
    assert normalize_rpe(Decimal("8.5"), None) == Decimal("8.5")
    assert normalize_rpe(None, Decimal("2.0")) == Decimal("8.0")
    assert normalize_rpe(None, Decimal("0.0")) == Decimal("10.0")
    assert normalize_rpe(None, None) is None


# ==============================================================================
# Weekly Effective Volume Tests
# ==============================================================================
def test_weekly_volume_excludes_warmup_and_respects_include_secondary_toggle() -> None:
    bench_muscles = (
        MuscleContribution(MuscleGroup.CHEST, Decimal("1.00")),
        MuscleContribution(MuscleGroup.TRICEPS, Decimal("0.50")),
        MuscleContribution(MuscleGroup.SHOULDERS, Decimal("0.50")),
    )
    sets = [
        # Warmup must be ignored completely
        VolumeSetInput(date(2026, 12, 7), SetType.WARMUP, bench_muscles),
        # Two effective sets (working + failure) in Week of Dec 7
        VolumeSetInput(date(2026, 12, 7), SetType.WORKING, bench_muscles),
        VolumeSetInput(date(2026, 12, 9), SetType.FAILURE, bench_muscles),
        # One working set in next ISO week (Week of Dec 14)
        VolumeSetInput(date(2026, 12, 15), SetType.WORKING, bench_muscles),
    ]

    with_secondary = compute_weekly_effective_volume(sets, include_secondary=True)
    assert len(with_secondary) == 2
    assert with_secondary[0].week_start == date(2026, 12, 7)
    assert with_secondary[0].muscle_sets[MuscleGroup.CHEST] == Decimal("2.00")
    assert with_secondary[0].muscle_sets[MuscleGroup.TRICEPS] == Decimal("1.00")
    assert with_secondary[0].muscle_sets[MuscleGroup.SHOULDERS] == Decimal("1.00")
    assert with_secondary[0].total_effective_sets == Decimal("4.00")

    primary_only = compute_weekly_effective_volume(sets, include_secondary=False)
    assert primary_only[0].muscle_sets == {MuscleGroup.CHEST: Decimal("2.00")}
    assert primary_only[0].total_effective_sets == Decimal("2.00")
    assert primary_only[1].week_start == date(2026, 12, 14)
    assert primary_only[1].muscle_sets == {MuscleGroup.CHEST: Decimal("1.00")}


# ==============================================================================
# Double Progression Engine Tests (Cold Start + All 3 Paths)
# ==============================================================================
def test_double_progression_cold_start_and_warmup_only() -> None:
    empty_rec = recommend_double_progression(
        recent_sessions=[],
        target_rep_min=8,
        target_rep_max=12,
        is_compound=True,
        primary_muscle=MuscleGroup.CHEST,
    )
    assert empty_rec.action == ProgressionAction.INSUFFICIENT_DATA
    assert empty_rec.recommended_weight_kg is None
    assert empty_rec.sessions_analyzed == 0

    warmup_only_session = SessionPerformance(
        session_date=date(2026, 12, 1),
        sets=(SetPerformance(Decimal("60.00"), 12, Decimal("5.0"), SetType.WARMUP),),
    )
    warmup_rec = recommend_double_progression(
        recent_sessions=[warmup_only_session],
        target_rep_min=8,
        target_rep_max=12,
        is_compound=True,
        primary_muscle=MuscleGroup.CHEST,
    )
    assert warmup_rec.action == ProgressionAction.INSUFFICIENT_DATA


def test_double_progression_increase_weight_upper_and_lower_compounds() -> None:
    # Upper-body compound hitting top of 8-12 with avg RPE 7.5 -> +2.50 kg, reset to 8
    upper_sessions = [
        SessionPerformance(
            session_date=date(2026, 12, 1),
            sets=(
                SetPerformance(Decimal("40.00"), 10, Decimal("5.0"), SetType.WARMUP),
                SetPerformance(Decimal("80.00"), 12, Decimal("7.5"), SetType.WORKING),
                SetPerformance(Decimal("80.00"), 12, Decimal("8.0"), SetType.WORKING),
            ),
        )
    ]
    upper_rec = recommend_double_progression(
        recent_sessions=upper_sessions,
        target_rep_min=8,
        target_rep_max=12,
        is_compound=True,
        primary_muscle=MuscleGroup.CHEST,
    )
    assert upper_rec.action == ProgressionAction.INCREASE_WEIGHT
    assert upper_rec.load_delta_kg == Decimal("2.50")
    assert upper_rec.recommended_weight_kg == Decimal("82.50")
    assert upper_rec.recommended_rep_target == 8

    # Lower-body compound (Quads) hitting top of 5-8 with avg RPE 8.0 -> +5.00 kg, reset to 5
    lower_sessions = [
        SessionPerformance(
            session_date=date(2026, 12, 2),
            sets=(
                SetPerformance(Decimal("120.00"), 8, Decimal("8.0"), SetType.WORKING),
                SetPerformance(Decimal("120.00"), 8, Decimal("8.0"), SetType.WORKING),
            ),
        )
    ]
    lower_rec = recommend_double_progression(
        recent_sessions=lower_sessions,
        target_rep_min=5,
        target_rep_max=8,
        is_compound=True,
        primary_muscle=MuscleGroup.QUADS,
    )
    assert lower_rec.action == ProgressionAction.INCREASE_WEIGHT
    assert lower_rec.load_delta_kg == Decimal("5.00")
    assert lower_rec.recommended_weight_kg == Decimal("125.00")
    assert lower_rec.recommended_rep_target == 5


def test_double_progression_increase_reps_and_reduce_or_consolidate() -> None:
    # Path 2: High RPE (8.5) even at top reps OR mid-range reps -> hold weight, seek +1 rep
    mid_sessions = [
        SessionPerformance(
            session_date=date(2026, 12, 1),
            sets=(
                SetPerformance(Decimal("80.00"), 10, Decimal("8.5"), SetType.WORKING),
                SetPerformance(Decimal("80.00"), 9, Decimal("9.0"), SetType.WORKING),
            ),
        )
    ]
    rep_rec = recommend_double_progression(
        recent_sessions=mid_sessions,
        target_rep_min=8,
        target_rep_max=12,
        is_compound=True,
        primary_muscle=MuscleGroup.CHEST,
    )
    assert rep_rec.action == ProgressionAction.INCREASE_REPS
    assert rep_rec.recommended_weight_kg == Decimal("80.00")
    assert rep_rec.recommended_rep_target == 10

    # Hitting top reps at RPE 9.0 must NOT jump weight yet
    high_rpe_top = [
        SessionPerformance(
            session_date=date(2026, 12, 1),
            sets=(SetPerformance(Decimal("80.00"), 12, Decimal("9.0"), SetType.WORKING),),
        )
    ]
    consolidate_top = recommend_double_progression(
        recent_sessions=high_rpe_top,
        target_rep_min=8,
        target_rep_max=12,
        is_compound=True,
        primary_muscle=MuscleGroup.CHEST,
    )
    assert consolidate_top.action == ProgressionAction.INCREASE_REPS
    assert consolidate_top.recommended_weight_kg == Decimal("80.00")

    # Path 3: Below target_rep_min at RPE >= 9.5 -> reduce/consolidate
    overshot_sessions = [
        SessionPerformance(
            session_date=date(2026, 12, 5),
            sets=(
                SetPerformance(Decimal("100.00"), 6, Decimal("9.5"), SetType.FAILURE),
                SetPerformance(Decimal("100.00"), 5, Decimal("10.0"), SetType.FAILURE),
            ),
        )
    ]
    reduce_rec = recommend_double_progression(
        recent_sessions=overshot_sessions,
        target_rep_min=8,
        target_rep_max=12,
        is_compound=True,
        primary_muscle=MuscleGroup.CHEST,
    )
    assert reduce_rec.action == ProgressionAction.REDUCE_OR_CONSOLIDATE
    assert reduce_rec.recommended_weight_kg is not None
    assert reduce_rec.recommended_weight_kg < Decimal("100.00")
    assert reduce_rec.recommended_rep_target == 8


# ==============================================================================
# Stagnation / Plateau Detector Tests
# ==============================================================================
def test_stagnation_detector_flags_compound_plateau_and_ignores_isolation_or_short_span() -> None:
    ex_id = uuid.uuid4()

    # 3 consecutive active weeks with non-improving e1RM -> plateau_detected = True
    stagnant_points = [
        SessionE1RMPoint(uuid.uuid4(), date(2026, 11, 23), Decimal("120.00")),
        SessionE1RMPoint(uuid.uuid4(), date(2026, 11, 30), Decimal("120.00")),
        SessionE1RMPoint(uuid.uuid4(), date(2026, 12, 7), Decimal("118.50")),
    ]
    plateau = detect_stagnation(ex_id, "Barbell Bench Press", True, stagnant_points)
    assert plateau.plateau_detected is True
    assert plateau.consecutive_stagnant_weeks == 3
    assert plateau.deload_suggestion is not None
    assert "10-15%" in plateau.deload_suggestion
    assert "40%" in plateau.deload_suggestion

    # Same data on isolation lift -> plateau_detected = False
    iso_result = detect_stagnation(ex_id, "Cable Chest Fly", False, stagnant_points)
    assert iso_result.plateau_detected is False

    # Improving compound lift -> plateau_detected = False
    improving_points = [
        SessionE1RMPoint(uuid.uuid4(), date(2026, 11, 23), Decimal("120.00")),
        SessionE1RMPoint(uuid.uuid4(), date(2026, 11, 30), Decimal("120.00")),
        SessionE1RMPoint(uuid.uuid4(), date(2026, 12, 7), Decimal("122.50")),
    ]
    progressing = detect_stagnation(ex_id, "Barbell Bench Press", True, improving_points)
    assert progressing.plateau_detected is False

    # 3 sessions within the same single week (< 3 weeks and < 21 days) -> False
    same_week_points = [
        SessionE1RMPoint(uuid.uuid4(), date(2026, 12, 7), Decimal("120.00")),
        SessionE1RMPoint(uuid.uuid4(), date(2026, 12, 9), Decimal("120.00")),
        SessionE1RMPoint(uuid.uuid4(), date(2026, 12, 11), Decimal("119.00")),
    ]
    too_short = detect_stagnation(ex_id, "Barbell Bench Press", True, same_week_points)
    assert too_short.plateau_detected is False


# ==============================================================================
# 7-Day Calendar Rolling Average Bodyweight Trend Tests
# ==============================================================================
def test_bodyweight_7d_calendar_rolling_average_handles_missing_days() -> None:
    # Gap between Dec 2 and Dec 10 tests calendar window [D - 6d, D] vs naive 7-row window
    entries = [
        BodyweightEntry(date(2026, 12, 1), Decimal("80.00")),
        BodyweightEntry(date(2026, 12, 2), Decimal("82.00")),
        BodyweightEntry(date(2026, 12, 10), Decimal("78.00")),
        BodyweightEntry(date(2026, 12, 12), Decimal("76.00")),
    ]
    trend = compute_bodyweight_trend(entries)

    assert len(trend.points) == 4
    # Dec 1: [Nov 25..Dec 1] -> [80.00]
    assert trend.points[0].rolling_avg_7d == Decimal("80.00")
    assert trend.points[0].window_sample_count == 1
    # Dec 2: [Nov 26..Dec 2] -> [80.00, 82.00] -> 81.00
    assert trend.points[1].rolling_avg_7d == Decimal("81.00")
    assert trend.points[1].window_sample_count == 2
    # Dec 10: [Dec 4..Dec 10] -> ONLY Dec 10 (Dec 1 & Dec 2 are outside calendar window!)
    assert trend.points[2].rolling_avg_7d == Decimal("78.00")
    assert trend.points[2].window_sample_count == 1
    # Dec 12: [Dec 6..Dec 12] -> [78.00, 76.00] -> 77.00
    assert trend.points[3].rolling_avg_7d == Decimal("77.00")
    assert trend.points[3].window_sample_count == 2

    # Net weekly change: latest (Dec 12 -> 77.00) - closest <= Dec 5 (Dec 2 -> 81.00) = -4.00
    assert trend.latest_weight_kg == Decimal("76.00")
    assert trend.latest_rolling_avg_7d == Decimal("77.00")
    assert trend.net_weekly_change_kg == Decimal("-4.00")


def test_bodyweight_trend_empty_series() -> None:
    empty = compute_bodyweight_trend([])
    assert empty.points == ()
    assert empty.latest_weight_kg is None
    assert empty.latest_rolling_avg_7d is None
    assert empty.net_weekly_change_kg is None
