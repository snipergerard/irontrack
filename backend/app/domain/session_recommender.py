import math
import uuid
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from app.domain.epley import calculate_epley_1rm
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
    iso_week_start,
)
from app.models.enums import EquipmentType, MuscleGroup, SetType

_TWO_DP = Decimal("0.01")
_PLATE_STEP = Decimal("2.50")
_RECOVERY_THRESHOLD_HOURS = 48.0

_MUSCLE_PRIORITY_ORDER: tuple[MuscleGroup, ...] = (
    MuscleGroup.CHEST,
    MuscleGroup.BACK,
    MuscleGroup.QUADS,
    MuscleGroup.HAMSTRINGS,
    MuscleGroup.SHOULDERS,
    MuscleGroup.GLUTES,
    MuscleGroup.BICEPS,
    MuscleGroup.TRICEPS,
    MuscleGroup.CALVES,
    MuscleGroup.CORE,
    MuscleGroup.TRAPS,
    MuscleGroup.FOREARMS,
)
_MUSCLE_RANK: dict[MuscleGroup, int] = {
    muscle: idx for idx, muscle in enumerate(_MUSCLE_PRIORITY_ORDER)
}
_COLD_START_MUSCLES: tuple[MuscleGroup, ...] = (
    MuscleGroup.CHEST,
    MuscleGroup.BACK,
    MuscleGroup.QUADS,
)


@dataclass(frozen=True)
class RecommenderExercise:
    """Database-free catalog exercise projection for session planning."""

    id: uuid.UUID
    name: str
    equipment: EquipmentType
    is_compound: bool
    primary_muscle: MuscleGroup
    secondary_muscles: tuple[MuscleGroup, ...]
    contributions: tuple[MuscleContribution, ...]
    default_increment_kg: Decimal
    default_rest_seconds: int
    form_cues: tuple[str, ...]


@dataclass(frozen=True)
class RecommenderSet:
    """Database-free projection of a historically logged set."""

    exercise_id: uuid.UUID
    set_type: SetType
    weight_kg: Decimal
    reps: int
    rpe: Decimal | None


@dataclass(frozen=True)
class RecommenderSession:
    """Database-free projection of a completed historical workout session."""

    session_id: uuid.UUID
    started_at: datetime
    completed_at: datetime | None
    sets: tuple[RecommenderSet, ...]


@dataclass(frozen=True)
class ExerciseTargetPreset:
    """Optional user routine targets for an exercise."""

    rep_range_min: int
    rep_range_max: int
    target_rpe: Decimal | None
    progression_increment_kg: Decimal | None


@dataclass(frozen=True)
class MuscleRecoveryStatus:
    """Recovery and weekly volume deficit status for a selected muscle group."""

    muscle_group: MuscleGroup
    hours_since_last_trained: float | None
    weekly_sets_completed: Decimal
    weekly_sets_remaining: Decimal
    is_recovered: bool


@dataclass(frozen=True)
class WarmupSetStep:
    """Single structured ramp-up set prior to the main compound working sets."""

    set_number: int
    percentage_of_working_weight: int | None
    weight_kg: Decimal | None
    reps: int
    rest_seconds: int
    note: str


@dataclass(frozen=True)
class WarmupProtocol:
    """Structured warmup guide anchored to the first compound lift of the session."""

    target_exercise_id: uuid.UUID | None
    target_exercise_name: str | None
    general_warmup_minutes: int
    general_guidance: str
    ramp_up_sets: tuple[WarmupSetStep, ...]


@dataclass(frozen=True)
class RecommendedExercisePlan:
    """Single ordered exercise prescription inside a recommended workout session."""

    order: int
    exercise_id: uuid.UUID
    exercise_name: str
    equipment: EquipmentType
    is_compound: bool
    primary_muscle: MuscleGroup
    recommended_sets: int
    target_rep_min: int
    target_rep_max: int
    target_rpe: Decimal
    recommended_weight_kg: Decimal | None
    progression_action: ProgressionAction
    progression_message: str
    deload_applied: bool
    deload_note: str | None
    default_rest_seconds: int
    form_cues: tuple[str, ...]
    selection_reason: str


@dataclass(frozen=True)
class SessionRecommendation:
    """Complete ready-to-train workout session recommendation."""

    is_cold_start: bool
    available_minutes: int
    estimated_duration_minutes: int
    weekly_set_target: Decimal
    include_secondary: bool
    selected_muscle_groups: tuple[MuscleRecoveryStatus, ...]
    rationale: str
    recovery_warning: str | None
    warmup_protocol: WarmupProtocol
    exercises: tuple[RecommendedExercisePlan, ...]


def round_to_plate_increment(weight_kg: Decimal, minimum_kg: Decimal = Decimal("5.00")) -> Decimal:
    """Round a weight to the nearest 2.5 kg plate step while respecting minimum load."""
    if weight_kg <= Decimal("0"):
        return Decimal("0.00")
    steps = (weight_kg / _PLATE_STEP).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    rounded = (steps * _PLATE_STEP).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
    if rounded < minimum_kg:
        return minimum_kg.quantize(_TWO_DP, rounding=ROUND_HALF_UP)
    return rounded


def _estimate_set_minutes(exercise: RecommenderExercise) -> Decimal:
    if exercise.is_compound:
        raw = (Decimal("45") + Decimal(exercise.default_rest_seconds)) / Decimal("60")
        return max(Decimal("3.50"), raw.quantize(_TWO_DP, rounding=ROUND_HALF_UP))
    raw = (Decimal("40") + Decimal(exercise.default_rest_seconds)) / Decimal("60")
    return max(Decimal("2.00"), raw.quantize(_TWO_DP, rounding=ROUND_HALF_UP))


def _default_rep_range(is_compound: bool) -> tuple[int, int]:
    return (5, 8) if is_compound else (8, 12)


def _build_warmup_protocol(
    anchor_exercise: RecommendedExercisePlan | None,
    warmup_minutes: int,
) -> WarmupProtocol:
    general_guidance = (
        f"Spend {warmup_minutes} minutes on light cardio and dynamic joint mobility "
        "for the target muscle groups before starting ramp-up sets."
    )
    if anchor_exercise is None:
        return WarmupProtocol(
            target_exercise_id=None,
            target_exercise_name=None,
            general_warmup_minutes=warmup_minutes,
            general_guidance=general_guidance,
            ramp_up_sets=(),
        )

    working_weight = anchor_exercise.recommended_weight_kg
    if working_weight is None or working_weight < Decimal("25.00"):
        return WarmupProtocol(
            target_exercise_id=anchor_exercise.exercise_id,
            target_exercise_name=anchor_exercise.exercise_name,
            general_warmup_minutes=warmup_minutes,
            general_guidance=(
                f"{general_guidance} Since no prior working load is recorded yet, "
                "use light technique sets to establish a comfortable starting weight."
            ),
            ramp_up_sets=(
                WarmupSetStep(
                    set_number=1,
                    percentage_of_working_weight=None,
                    weight_kg=None,
                    reps=10,
                    rest_seconds=60,
                    note="Empty bar or very light load focusing on full range of motion.",
                ),
                WarmupSetStep(
                    set_number=2,
                    percentage_of_working_weight=None,
                    weight_kg=None,
                    reps=6,
                    rest_seconds=90,
                    note="Light rehearsal set (~RPE 5) to dial in tempo and bracing.",
                ),
            ),
        )

    min_bar = (
        Decimal("20.00")
        if anchor_exercise.equipment == EquipmentType.BARBELL
        else Decimal("5.00")
    )
    step_50 = round_to_plate_increment(working_weight * Decimal("0.50"), minimum_kg=min_bar)
    step_70 = round_to_plate_increment(working_weight * Decimal("0.70"), minimum_kg=min_bar)

    ramp_sets: list[WarmupSetStep] = [
        WarmupSetStep(
            set_number=1,
            percentage_of_working_weight=50,
            weight_kg=step_50,
            reps=8,
            rest_seconds=60,
            note="Smooth, controlled reps to groove bar path and warm joints.",
        ),
        WarmupSetStep(
            set_number=2,
            percentage_of_working_weight=70,
            weight_kg=step_70,
            reps=5,
            rest_seconds=90,
            note="Crisp concentric intent to potentiate the nervous system without fatigue.",
        ),
    ]
    if working_weight >= Decimal("80.00"):
        step_85 = round_to_plate_increment(working_weight * Decimal("0.85"), minimum_kg=min_bar)
        ramp_sets.append(
            WarmupSetStep(
                set_number=3,
                percentage_of_working_weight=85,
                weight_kg=step_85,
                reps=2,
                rest_seconds=120,
                note="Heavy primer double to prepare bracing for top working sets.",
            )
        )

    return WarmupProtocol(
        target_exercise_id=anchor_exercise.exercise_id,
        target_exercise_name=anchor_exercise.exercise_name,
        general_warmup_minutes=warmup_minutes,
        general_guidance=general_guidance,
        ramp_up_sets=tuple(ramp_sets),
    )


def recommend_session(
    *,
    now: datetime,
    available_minutes: int,
    weekly_set_target: Decimal,
    include_secondary: bool,
    catalog: Sequence[RecommenderExercise],
    completed_sessions: Sequence[RecommenderSession],
    active_prescriptions: Mapping[uuid.UUID, ExerciseTargetPreset] | None = None,
    focus_muscles: Sequence[MuscleGroup] | None = None,
) -> SessionRecommendation:
    """Deterministically plan today's strength training session from history and time budget."""
    prescriptions = active_prescriptions or {}
    catalog_by_id: dict[uuid.UUID, RecommenderExercise] = {ex.id: ex for ex in catalog}
    catalog_by_primary: dict[MuscleGroup, list[RecommenderExercise]] = defaultdict(list)
    for ex in catalog:
        catalog_by_primary[ex.primary_muscle].append(ex)

    ordered_sessions = sorted(
        completed_sessions,
        key=lambda item: item.completed_at or item.started_at,
    )

    # 1. Analyze current ISO week effective volume & primary muscle recovery hours
    current_week_monday = iso_week_start(now.date())
    week_volume_inputs: list[VolumeSetInput] = []
    last_primary_trained_at: dict[MuscleGroup, datetime] = {}
    sessions_by_exercise: dict[uuid.UUID, list[RecommenderSession]] = defaultdict(list)
    has_any_effective_history = False

    for session in ordered_sessions:
        session_ts = session.completed_at or session.started_at
        session_day = session.started_at.date()
        seen_ex_in_session: set[uuid.UUID] = set()

        for logged_set in session.sets:
            exercise = catalog_by_id.get(logged_set.exercise_id)
            if exercise is None:
                continue
            if logged_set.exercise_id not in seen_ex_in_session:
                seen_ex_in_session.add(logged_set.exercise_id)
                sessions_by_exercise[logged_set.exercise_id].append(session)

            if logged_set.set_type == SetType.WARMUP:
                continue

            has_any_effective_history = True
            prev_ts = last_primary_trained_at.get(exercise.primary_muscle)
            if prev_ts is None or session_ts > prev_ts:
                last_primary_trained_at[exercise.primary_muscle] = session_ts

            if session_day >= current_week_monday:
                week_volume_inputs.append(
                    VolumeSetInput(
                        session_date=session_day,
                        set_type=logged_set.set_type,
                        contributions=exercise.contributions,
                    )
                )

    weekly_volumes = compute_weekly_effective_volume(
        week_volume_inputs,
        include_secondary=include_secondary,
    )
    current_week_sets: dict[MuscleGroup, Decimal] = {}
    for entry in weekly_volumes:
        if entry.week_start == current_week_monday:
            current_week_sets = entry.muscle_sets
            break

    available_muscles = sorted(
        catalog_by_primary.keys(),
        key=lambda muscle: _MUSCLE_RANK.get(muscle, 99),
    )

    def _build_muscle_status(muscle: MuscleGroup) -> MuscleRecoveryStatus:
        last_ts = last_primary_trained_at.get(muscle)
        hours: float | None = None
        if last_ts is not None:
            hours = round(max(0.0, (now - last_ts).total_seconds() / 3600.0), 1)
        completed = current_week_sets.get(muscle, Decimal("0.00")).quantize(_TWO_DP)
        remaining = max(Decimal("0.00"), weekly_set_target - completed).quantize(_TWO_DP)
        recovered = hours is None or hours >= _RECOVERY_THRESHOLD_HOURS
        return MuscleRecoveryStatus(
            muscle_group=muscle,
            hours_since_last_trained=hours,
            weekly_sets_completed=completed,
            weekly_sets_remaining=remaining,
            is_recovered=recovered,
        )

    all_statuses = {muscle: _build_muscle_status(muscle) for muscle in available_muscles}
    is_cold_start = not has_any_effective_history
    max_muscles = 2 if available_minutes <= 35 else 3
    recovery_warning: str | None = None
    selected_muscles: list[MuscleGroup] = []

    if focus_muscles:
        deduped_focus = [m for m in dict.fromkeys(focus_muscles) if m in catalog_by_primary]
        selected_muscles = deduped_focus[:3]
        fatigued_focus = [
            all_statuses[m] for m in selected_muscles if not all_statuses[m].is_recovered
        ]
        if fatigued_focus:
            details = ", ".join(
                f"{st.muscle_group.value} ({st.hours_since_last_trained:.0f}h ago)"
                for st in fatigued_focus
                if st.hours_since_last_trained is not None
            )
            recovery_warning = (
                f"Focused muscle group(s) trained under 48h ago: {details}. "
                "Volume and intensity should be managed conservatively today."
            )
    elif is_cold_start:
        starters = [m for m in _COLD_START_MUSCLES if m in catalog_by_primary]
        if not starters:
            starters = available_muscles
        selected_muscles = starters[:max_muscles]
    else:
        recovered_list = [
            all_statuses[m] for m in available_muscles if all_statuses[m].is_recovered
        ]
        if recovered_list:
            recovered_list.sort(
                key=lambda st: (
                    -st.weekly_sets_remaining,
                    -(
                        st.hours_since_last_trained
                        if st.hours_since_last_trained is not None
                        else 100000.0
                    ),
                    _MUSCLE_RANK.get(st.muscle_group, 99),
                )
            )
            selected_muscles = [st.muscle_group for st in recovered_list[:max_muscles]]
        else:
            # All available muscles trained within the last 48h -> pick most rested + warn
            fatigued_list = sorted(
                all_statuses.values(),
                key=lambda st: (
                    -(st.hours_since_last_trained or 0.0),
                    -st.weekly_sets_remaining,
                    _MUSCLE_RANK.get(st.muscle_group, 99),
                ),
            )
            selected_muscles = [
                st.muscle_group for st in fatigued_list[: min(2, len(fatigued_list))]
            ]
            recovery_warning = (
                "All available muscle groups were trained within the last 48 hours. "
                "Selected the most rested group(s) with conservative volume — consider "
                "light technique work or an active recovery day."
            )

    selected_statuses = tuple(all_statuses[m] for m in selected_muscles)

    # 2. Identify exercises from the single most recent completed session for variety
    last_session_exercise_ids: set[uuid.UUID] = set()
    if ordered_sessions:
        latest_session = ordered_sessions[-1]
        last_session_exercise_ids = {
            s.exercise_id for s in latest_session.sets if s.set_type != SetType.WARMUP
        }

    # 3. Time budget planning (compounds first, then isolations)
    warmup_minutes = 6 if available_minutes <= 35 else 8
    working_budget = Decimal(available_minutes - warmup_minutes)
    used_minutes = Decimal("0.00")

    chosen_entries: list[tuple[RecommenderExercise, int, str]] = []
    chosen_ids: set[uuid.UUID] = set()

    def _pick_best_candidate(
        muscle: MuscleGroup,
        *,
        want_compound: bool,
    ) -> tuple[RecommenderExercise | None, bool]:
        candidates = [
            ex
            for ex in catalog_by_primary.get(muscle, [])
            if ex.is_compound == want_compound and ex.id not in chosen_ids
        ]
        if not candidates:
            return None, False

        # Prefer exercises NOT done in the most recent session when alternatives exist
        fresh = [ex for ex in candidates if ex.id not in last_session_exercise_ids]
        if fresh:
            return fresh[0], True
        return candidates[0], False

    # Phase A: Compound backbone (prioritize 2 compounds in short sessions, up to 3 in longer)
    max_compounds = 2 if available_minutes <= 35 else 3
    base_compound_sets = 2 if available_minutes <= 25 or recovery_warning else 3

    for muscle in selected_muscles:
        if len(chosen_entries) >= max_compounds:
            break
        candidate, avoided_repeat = _pick_best_candidate(muscle, want_compound=True)
        if candidate is None:
            candidate, avoided_repeat = _pick_best_candidate(muscle, want_compound=False)
        if candidate is None:
            continue

        set_cost = _estimate_set_minutes(candidate)
        target_sets = base_compound_sets
        while target_sets >= 2 and used_minutes + (set_cost * target_sets) > working_budget:
            target_sets -= 1
        if target_sets < 2:
            if not chosen_entries and used_minutes + set_cost <= working_budget:
                target_sets = 1
            else:
                continue

        used_minutes += set_cost * target_sets
        chosen_ids.add(candidate.id)
        suffix = (
            " (varied from your last session)."
            if avoided_repeat and last_session_exercise_ids
            else "."
        )
        reason = (
            f"Primary {'compound' if candidate.is_compound else 'movement'} "
            f"for {muscle.value}{suffix}"
        )
        chosen_entries.append((candidate, target_sets, reason))

    # Phase B: Add isolation / accessory work when time budget allows (skipped on tight 25-35m)
    if available_minutes > 35:
        base_iso_sets = 2 if recovery_warning else 3
        # First pass: isolation exercises for selected muscles
        for muscle in selected_muscles:
            candidate, avoided_repeat = _pick_best_candidate(muscle, want_compound=False)
            if candidate is None:
                continue
            set_cost = _estimate_set_minutes(candidate)
            target_sets = base_iso_sets
            while target_sets >= 2 and used_minutes + (set_cost * target_sets) > working_budget:
                target_sets -= 1
            if target_sets < 2:
                continue

            used_minutes += set_cost * target_sets
            chosen_ids.add(candidate.id)
            reason = (
                f"Targeted accessory volume for {muscle.value}"
                + (" (fresh variation)." if avoided_repeat and last_session_exercise_ids else ".")
            )
            chosen_entries.append((candidate, target_sets, reason))

        # Second pass for longer sessions (60-120 min): add secondary compound or extra accessory
        if available_minutes >= 60:
            for muscle in selected_muscles:
                candidate, _ = _pick_best_candidate(muscle, want_compound=True)
                if candidate is None:
                    candidate, _ = _pick_best_candidate(muscle, want_compound=False)
                if candidate is None:
                    continue
                set_cost = _estimate_set_minutes(candidate)
                target_sets = 3 if not recovery_warning else 2
                if used_minutes + (set_cost * target_sets) <= working_budget:
                    used_minutes += set_cost * target_sets
                    chosen_ids.add(candidate.id)
                    chosen_entries.append(
                        (
                            candidate,
                            target_sets,
                            f"Additional {muscle.value} volume within your "
                            f"{available_minutes}-minute budget.",
                        )
                    )

    # Phase C: Top up sets up to 4 on compounds / 3 on isolations if substantial time remains
    if not recovery_warning and available_minutes >= 50:
        for idx, (ex, current_sets, reason) in enumerate(chosen_entries):
            max_sets = 4 if ex.is_compound else 3
            set_cost = _estimate_set_minutes(ex)
            while current_sets < max_sets and used_minutes + set_cost <= working_budget:
                current_sets += 1
                used_minutes += set_cost
            chosen_entries[idx] = (ex, current_sets, reason)

    # 4. Enforce strict ordering: compounds ALWAYS first, isolations last
    chosen_entries.sort(key=lambda item: (0 if item[0].is_compound else 1))

    # 5. Enrich each exercise with progression.py + stagnation.py (deload integration)
    plans: list[RecommendedExercisePlan] = []
    recomputed_working_minutes = Decimal("0.00")

    for order_idx, (ex, planned_sets, reason) in enumerate(chosen_entries, start=1):
        preset = prescriptions.get(ex.id)
        default_min, default_max = _default_rep_range(ex.is_compound)
        rep_min = preset.rep_range_min if preset is not None else default_min
        rep_max = preset.rep_range_max if preset is not None else default_max
        base_rpe = (
            preset.target_rpe
            if preset is not None and preset.target_rpe is not None
            else Decimal("8.0")
        )
        override_inc = (
            preset.progression_increment_kg
            if preset is not None and preset.progression_increment_kg is not None
            else ex.default_increment_kg
        )

        ex_sessions = sessions_by_exercise.get(ex.id, [])
        perf_history: list[SessionPerformance] = []
        e1rm_points: list[SessionE1RMPoint] = []

        for hist_session in ex_sessions:
            ex_sets = tuple(
                SetPerformance(
                    weight_kg=s.weight_kg,
                    reps=s.reps,
                    rpe=s.rpe,
                    set_type=s.set_type,
                )
                for s in hist_session.sets
                if s.exercise_id == ex.id
            )
            if ex_sets:
                perf_history.append(
                    SessionPerformance(
                        session_date=hist_session.started_at.date(),
                        sets=ex_sets,
                    )
                )
            best_e1rm = Decimal("0.00")
            for s in ex_sets:
                e1rm = calculate_epley_1rm(s.weight_kg, s.reps, s.set_type)
                if e1rm > best_e1rm:
                    best_e1rm = e1rm
            if best_e1rm > Decimal("0.00"):
                e1rm_points.append(
                    SessionE1RMPoint(
                        session_id=hist_session.session_id,
                        session_date=hist_session.started_at.date(),
                        best_e1rm_kg=best_e1rm,
                    )
                )

        progression = recommend_double_progression(
            recent_sessions=perf_history,
            target_rep_min=rep_min,
            target_rep_max=rep_max,
            is_compound=ex.is_compound,
            primary_muscle=ex.primary_muscle,
            override_increment_kg=override_inc,
        )

        final_sets = planned_sets
        final_weight = progression.recommended_weight_kg
        final_rpe = base_rpe
        deload_applied = False
        deload_note: str | None = None

        if ex.is_compound and e1rm_points:
            stagnation = detect_stagnation(
                exercise_id=ex.id,
                exercise_name=ex.name,
                is_compound=ex.is_compound,
                sessions=e1rm_points,
            )
            if stagnation.plateau_detected:
                deload_applied = True
                deload_note = stagnation.deload_suggestion
                final_sets = max(2, int(round(planned_sets * 0.6)))
                final_rpe = Decimal("7.0")
                reference_weight = final_weight or progression.latest_weight_kg
                if reference_weight is not None and reference_weight > Decimal("0"):
                    final_weight = round_to_plate_increment(
                        reference_weight * Decimal("0.875"),
                        minimum_kg=Decimal("5.00"),
                    )

        recomputed_working_minutes += _estimate_set_minutes(ex) * final_sets

        plans.append(
            RecommendedExercisePlan(
                order=order_idx,
                exercise_id=ex.id,
                exercise_name=ex.name,
                equipment=ex.equipment,
                is_compound=ex.is_compound,
                primary_muscle=ex.primary_muscle,
                recommended_sets=final_sets,
                target_rep_min=rep_min,
                target_rep_max=rep_max,
                target_rpe=final_rpe,
                recommended_weight_kg=final_weight,
                progression_action=progression.action,
                progression_message=progression.message,
                deload_applied=deload_applied,
                deload_note=deload_note,
                default_rest_seconds=ex.default_rest_seconds,
                form_cues=ex.form_cues,
                selection_reason=reason,
            )
        )

    estimated_total = min(
        available_minutes,
        warmup_minutes + int(math.ceil(float(recomputed_working_minutes))),
    )

    # 6. Build human-readable rationale & warmup protocol anchored on first compound
    anchor = next((p for p in plans if p.is_compound), plans[0] if plans else None)
    warmup_protocol = _build_warmup_protocol(anchor, warmup_minutes)

    if is_cold_start and not focus_muscles:
        muscle_names = ", ".join(st.muscle_group.value for st in selected_statuses)
        rationale = (
            f"Cold start: no prior completed workouts found. Recommended a balanced starter "
            f"session targeting {muscle_names} within your {available_minutes}-minute budget."
        )
    else:
        parts = []
        for st in selected_statuses:
            rest_desc = (
                f"{st.hours_since_last_trained:.0f}h rested"
                if st.hours_since_last_trained is not None
                else "fully rested (no recent session)"
            )
            parts.append(
                f"{st.muscle_group.value}: {rest_desc}, "
                f"{st.weekly_sets_remaining} sets remaining toward {weekly_set_target}/wk target"
            )
        prefix = (
            "Custom focus session — "
            if focus_muscles
            else "Prioritized by recovery (>=48h) and weekly volume deficit — "
        )
        rationale = prefix + "; ".join(parts) + "."

    return SessionRecommendation(
        is_cold_start=is_cold_start,
        available_minutes=available_minutes,
        estimated_duration_minutes=estimated_total,
        weekly_set_target=weekly_set_target.quantize(_TWO_DP),
        include_secondary=include_secondary,
        selected_muscle_groups=selected_statuses,
        rationale=rationale,
        recovery_warning=recovery_warning,
        warmup_protocol=warmup_protocol,
        exercises=tuple(plans),
    )
