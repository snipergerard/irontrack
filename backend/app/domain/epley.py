from decimal import ROUND_HALF_UP, Decimal

from app.models.enums import SetType

_TWO_DP = Decimal("0.01")
_ONE_DP = Decimal("0.1")
_EPLEY_DIVISOR = Decimal("30")


def calculate_epley_1rm(
    weight_kg: Decimal,
    reps: int,
    set_type: SetType = SetType.WORKING,
) -> Decimal:
    """Compute estimated 1RM using the Epley formula with strict edge-case handling.

    Rules:
    - Warmup sets are always excluded (return 0.00).
    - Zero/negative weight (e.g., unweighted bodyweight) or zero reps return 0.00.
    - Exactly 1 rep returns exact weight without formula inflation.
    - For reps > 1: weight_kg * (1 + reps / 30), rounded HALF_UP to 2 decimal places.
    """
    if set_type == SetType.WARMUP:
        return Decimal("0.00")
    if weight_kg <= Decimal("0") or reps <= 0:
        return Decimal("0.00")
    if reps == 1:
        return weight_kg.quantize(_TWO_DP, rounding=ROUND_HALF_UP)

    raw_estimate = weight_kg * (Decimal("1") + (Decimal(reps) / _EPLEY_DIVISOR))
    return raw_estimate.quantize(_TWO_DP, rounding=ROUND_HALF_UP)


def normalize_rpe(rpe: Decimal | None, rir: Decimal | None) -> Decimal | None:
    """Convert optional RPE or RIR input into canonical RPE (1.0 - 10.0).

    RPE and RIR relate strictly by: RPE = 10 - RIR.
    """
    if rpe is not None:
        return rpe.quantize(_ONE_DP, rounding=ROUND_HALF_UP)
    if rir is not None:
        converted = Decimal("10.0") - rir
        return converted.quantize(_ONE_DP, rounding=ROUND_HALF_UP)
    return None
