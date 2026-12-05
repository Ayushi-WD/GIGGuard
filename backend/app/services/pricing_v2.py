"""Version 2 weekly premium calculation.

Uses:
- Risk part: 40 + 45 * (risk_score / 100)               [40..85]
- Earnings part: clamp(10 * income / 500, 3, 20)        [3..20]
- Hours part: clamp(1.5 * (hours - 6), -3, +6)          [-3..+6]
- Steady-week discount: -2 * min(clean_weeks // 4, 4)   [-8..0]
- Total: clamp(round_half_up(sum), 35, 110)             [35..110]

Personal traits (gender, marital status, name, phone) are never accepted or used.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

MIN_V2_PREMIUM = Decimal("35.00")
MAX_V2_PREMIUM = Decimal("110.00")


def _clamp(value: Decimal, low: Decimal, high: Decimal) -> Decimal:
    return min(high, max(low, value))


@dataclass(frozen=True)
class V2PriceBreakdown:
    risk_score: Decimal
    checked_income: Decimal
    hours_per_day: Decimal
    clean_weeks_streak: int
    risk_part: Decimal
    earnings_part: Decimal
    hours_part: Decimal
    steady_week_discount: Decimal
    total_premium: Decimal


def calculate_v2_premium(
    *,
    risk_score: Decimal | float | int,
    checked_income: Decimal | float | int | None = None,
    hours_per_day: float | Decimal | None = None,
    clean_weeks_streak: int = 0,
) -> V2PriceBreakdown:
    """Compute the V2 weekly price and its 4-part breakdown.

    Safe on extreme or missing inputs: always returns a total in [35.00, 110.00].
    """
    try:
        risk = Decimal(str(risk_score))
        if not risk.is_finite():
            risk = Decimal("50")
    except Exception:
        risk = Decimal("50")
    risk = _clamp(risk, Decimal("0"), Decimal("100"))

    if checked_income is None:
        income = Decimal("0")
    else:
        try:
            income = Decimal(str(checked_income))
            if not income.is_finite() or income < 0:
                income = Decimal("0")
        except Exception:
            income = Decimal("0")

    if hours_per_day is None:
        hours = Decimal("6")
    else:
        try:
            hours = Decimal(str(hours_per_day))
            if not hours.is_finite() or hours < 0:
                hours = Decimal("6")
        except Exception:
            hours = Decimal("6")

    clean_weeks = max(0, int(clean_weeks_streak or 0))

    risk_part = (Decimal("40") + Decimal("45") * (risk / Decimal("100"))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    earnings_part = _clamp(
        Decimal("10") * income / Decimal("500"), Decimal("3"), Decimal("20")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    hours_part = _clamp(
        Decimal("1.5") * (hours - Decimal("6")), Decimal("-3"), Decimal("6")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    discount_steps = min(clean_weeks // 4, 4)
    steady_week_discount = Decimal(-2 * discount_steps).quantize(Decimal("0.01"))

    raw_total = risk_part + earnings_part + hours_part + steady_week_discount
    rounded_rupees = raw_total.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    total = _clamp(rounded_rupees, MIN_V2_PREMIUM, MAX_V2_PREMIUM).quantize(Decimal("0.01"))

    return V2PriceBreakdown(
        risk_score=risk.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        checked_income=income.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        hours_per_day=hours.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        clean_weeks_streak=clean_weeks,
        risk_part=risk_part,
        earnings_part=earnings_part,
        hours_part=hours_part,
        steady_week_discount=steady_week_discount,
        total_premium=total,
    )
