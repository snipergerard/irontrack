from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.models.enums import MuscleGroup, SetType

_TWO_DP = Decimal("0.01")
_PRIMARY_FACTOR = Decimal("1.00")


@dataclass(frozen=True)
class MuscleContribution:
    """Volume weighting for a single muscle group on an exercise."""

    muscle_group: MuscleGroup
    volume_factor: Decimal


@dataclass(frozen=True)
class VolumeSetInput:
    """Minimal domain projection of a performed set for weekly volume aggregation."""

    session_date: date
    set_type: SetType
    contributions: tuple[MuscleContribution, ...]


@dataclass(frozen=True)
class WeeklyMuscleVolume:
    """Aggregated effective set count per muscle group for a single ISO calendar week."""

    week_start: date
    muscle_sets: dict[MuscleGroup, Decimal]
    total_effective_sets: Decimal


def iso_week_start(target_date: date) -> date:
    """Return the Monday date starting the ISO calendar week of target_date."""
    return target_date - timedelta(days=target_date.weekday())


def compute_weekly_effective_volume(
    sets: Sequence[VolumeSetInput],
    include_secondary: bool = True,
) -> list[WeeklyMuscleVolume]:
    """Aggregate weekly effective sets per muscle group, excluding warmup sets.

    When include_secondary is False, only primary muscle mappings (volume_factor == 1.00)
    are counted.
    """
    weekly_buckets: dict[date, dict[MuscleGroup, Decimal]] = defaultdict(
        lambda: defaultdict(lambda: Decimal("0.00"))
    )

    for item in sets:
        if item.set_type == SetType.WARMUP:
            continue

        week_monday = iso_week_start(item.session_date)
        for contribution in item.contributions:
            if not include_secondary and contribution.volume_factor < _PRIMARY_FACTOR:
                continue
            weekly_buckets[week_monday][contribution.muscle_group] += contribution.volume_factor

    results: list[WeeklyMuscleVolume] = []
    for week_monday in sorted(weekly_buckets.keys()):
        raw_map = weekly_buckets[week_monday]
        normalized_map = {
            muscle: value.quantize(_TWO_DP, rounding=ROUND_HALF_UP)
            for muscle, value in sorted(raw_map.items(), key=lambda pair: pair[0].value)
        }
        total = sum(normalized_map.values(), Decimal("0.00")).quantize(
            _TWO_DP,
            rounding=ROUND_HALF_UP,
        )
        results.append(
            WeeklyMuscleVolume(
                week_start=week_monday,
                muscle_sets=normalized_map,
                total_effective_sets=total,
            )
        )

    return results
