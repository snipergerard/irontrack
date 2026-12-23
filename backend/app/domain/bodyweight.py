from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

_TWO_DP = Decimal("0.01")


@dataclass(frozen=True)
class BodyweightEntry:
    """Single calendar-dated bodyweight measurement."""

    logged_date: date
    weight_kg: Decimal


@dataclass(frozen=True)
class BodyweightTrendPoint:
    """Daily bodyweight paired with its true 7-day calendar rolling average."""

    logged_date: date
    weight_kg: Decimal
    rolling_avg_7d: Decimal
    window_sample_count: int


@dataclass(frozen=True)
class BodyweightTrendSummary:
    """Full bodyweight trend series plus net weekly rolling-average change."""

    points: tuple[BodyweightTrendPoint, ...]
    latest_weight_kg: Decimal | None
    latest_rolling_avg_7d: Decimal | None
    net_weekly_change_kg: Decimal | None


def compute_bodyweight_trend(entries: Sequence[BodyweightEntry]) -> BodyweightTrendSummary:
    """Compute a true 7-day calendar-window rolling average [D - 6 days, D].

    Missing weigh-in days are tolerated naturally because the window filters by
    calendar dates rather than taking a fixed count of rows.
    """
    if not entries:
        return BodyweightTrendSummary(
            points=(),
            latest_weight_kg=None,
            latest_rolling_avg_7d=None,
            net_weekly_change_kg=None,
        )

    ordered = sorted(entries, key=lambda item: item.logged_date)
    points: list[BodyweightTrendPoint] = []

    for idx, current in enumerate(ordered):
        window_start = current.logged_date - timedelta(days=6)
        window_weights: list[Decimal] = []
        # Scan backwards while within [D - 6 days, D]
        cursor = idx
        while cursor >= 0 and ordered[cursor].logged_date >= window_start:
            window_weights.append(ordered[cursor].weight_kg)
            cursor -= 1

        avg = (sum(window_weights, Decimal("0")) / Decimal(len(window_weights))).quantize(
            _TWO_DP,
            rounding=ROUND_HALF_UP,
        )
        points.append(
            BodyweightTrendPoint(
                logged_date=current.logged_date,
                weight_kg=current.weight_kg.quantize(_TWO_DP, rounding=ROUND_HALF_UP),
                rolling_avg_7d=avg,
                window_sample_count=len(window_weights),
            )
        )

    latest = points[-1]
    reference_cutoff = latest.logged_date - timedelta(days=7)
    reference_point: BodyweightTrendPoint | None = None
    for point in reversed(points[:-1]):
        if point.logged_date <= reference_cutoff:
            reference_point = point
            break

    net_weekly_change: Decimal | None = None
    if reference_point is not None:
        net_weekly_change = (latest.rolling_avg_7d - reference_point.rolling_avg_7d).quantize(
            _TWO_DP,
            rounding=ROUND_HALF_UP,
        )

    return BodyweightTrendSummary(
        points=tuple(points),
        latest_weight_kg=latest.weight_kg,
        latest_rolling_avg_7d=latest.rolling_avg_7d,
        net_weekly_change_kg=net_weekly_change,
    )
