import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.volume import iso_week_start


@dataclass(frozen=True)
class SessionE1RMPoint:
    """Best effective estimated 1RM achieved for an exercise in a completed session."""

    session_id: uuid.UUID
    session_date: date
    best_e1rm_kg: Decimal


@dataclass(frozen=True)
class StagnationAssessment:
    """Plateau and deload detection outcome for an exercise."""

    exercise_id: uuid.UUID
    exercise_name: str
    is_compound: bool
    plateau_detected: bool
    consecutive_stagnant_weeks: int
    baseline_e1rm_kg: Decimal | None
    latest_e1rm_kg: Decimal | None
    deload_suggestion: str | None


def detect_stagnation(
    exercise_id: uuid.UUID,
    exercise_name: str,
    is_compound: bool,
    sessions: Sequence[SessionE1RMPoint],
) -> StagnationAssessment:
    """Detect strength plateaus on compound lifts over >= 3 consecutive active weeks.

    A plateau is flagged when:
    - The exercise is a compound movement (`is_compound=True`).
    - The athlete has at least 3 distinct active ISO weeks OR at least 3 sessions
      spanning >= 21 calendar days.
    - Across the 3 most recent active weeks, the weekly best e1RM fails to improve
      (remains equal or decreases monotonically: w2 <= w1 and w3 <= w2).
    """
    valid_sessions = sorted(
        (point for point in sessions if point.best_e1rm_kg > Decimal("0")),
        key=lambda item: item.session_date,
    )

    if not is_compound or len(valid_sessions) < 3:
        latest = valid_sessions[-1].best_e1rm_kg if valid_sessions else None
        return StagnationAssessment(
            exercise_id=exercise_id,
            exercise_name=exercise_name,
            is_compound=is_compound,
            plateau_detected=False,
            consecutive_stagnant_weeks=0,
            baseline_e1rm_kg=valid_sessions[0].best_e1rm_kg if valid_sessions else None,
            latest_e1rm_kg=latest,
            deload_suggestion=None,
        )

    # Aggregate best e1RM per ISO calendar week
    weekly_best_map: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for point in valid_sessions:
        week_monday = iso_week_start(point.session_date)
        if point.best_e1rm_kg > weekly_best_map[week_monday]:
            weekly_best_map[week_monday] = point.best_e1rm_kg

    ordered_weeks = sorted(weekly_best_map.keys())
    span_days = (valid_sessions[-1].session_date - valid_sessions[0].session_date).days

    if len(ordered_weeks) < 3 and span_days < 21:
        return StagnationAssessment(
            exercise_id=exercise_id,
            exercise_name=exercise_name,
            is_compound=is_compound,
            plateau_detected=False,
            consecutive_stagnant_weeks=0,
            baseline_e1rm_kg=weekly_best_map[ordered_weeks[0]],
            latest_e1rm_kg=weekly_best_map[ordered_weeks[-1]],
            deload_suggestion=None,
        )

    weekly_bests = [weekly_best_map[week] for week in ordered_weeks]

    # Count trailing consecutive weeks without improvement
    stagnant_streak = 1
    for idx in range(len(weekly_bests) - 1, 0, -1):
        if weekly_bests[idx] <= weekly_bests[idx - 1]:
            stagnant_streak += 1
        else:
            break

    plateau_detected = stagnant_streak >= 3
    baseline_index = max(0, len(weekly_bests) - stagnant_streak)
    baseline_e1rm = weekly_bests[baseline_index]
    latest_e1rm = weekly_bests[-1]

    suggestion: str | None = None
    if plateau_detected:
        suggestion = (
            f"Plateau detected on {exercise_name} across {stagnant_streak} consecutive active "
            "weeks. Consider a 1-week deload: reduce working load by 10-15% or cut total "
            "set volume by 40%."
        )

    return StagnationAssessment(
        exercise_id=exercise_id,
        exercise_name=exercise_name,
        is_compound=is_compound,
        plateau_detected=plateau_detected,
        consecutive_stagnant_weeks=stagnant_streak if plateau_detected else 0,
        baseline_e1rm_kg=baseline_e1rm,
        latest_e1rm_kg=latest_e1rm,
        deload_suggestion=suggestion,
    )
