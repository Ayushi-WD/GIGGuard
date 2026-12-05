"""Validation script for GIG-Guard V2 pricing (Section 8).

Simulates 5,000 workers and checks:
- Median price, 10th and 90th percentiles
- Share of workers at ₹35 (floor) and ₹110 (ceiling): target < 5% at either end
- Span from 10th to 90th percentile: target >= ₹25
- Sensitivity when only risk, only income, or only hours changes
"""

import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.pricing_v2 import calculate_v2_premium  # noqa: E402


def percentile(sorted_vals: list[float], p: float) -> float:
    idx = (len(sorted_vals) - 1) * p / 100.0
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def main() -> int:
    rng = random.Random(20261201)
    n = 5000
    prices: list[float] = []

    for _ in range(n):
        risk = max(0.0, min(100.0, rng.gauss(48.0, 20.0)))
        income = max(120.0, min(1400.0, rng.gauss(520.0, 210.0)))
        hours = max(2.0, min(14.0, rng.gauss(7.5, 2.2)))
        clean_weeks = rng.choice([0, 0, 2, 4, 6, 8, 12, 16])
        res = calculate_v2_premium(
            risk_score=risk,
            checked_income=income,
            hours_per_day=hours,
            clean_weeks_streak=clean_weeks,
        )
        prices.append(float(res.total_premium))

    prices.sort()
    median = statistics.median(prices)
    p10 = percentile(prices, 10)
    p90 = percentile(prices, 90)
    span = p90 - p10
    at_floor = sum(1 for p in prices if p <= 35.0) / n * 100.0
    at_ceil = sum(1 for p in prices if p >= 110.0) / n * 100.0

    print(f"Simulated workers : {n}")
    print(f"Median price      : INR {median:.2f}")
    print(f"10th percentile   : INR {p10:.2f}")
    print(f"90th percentile   : INR {p90:.2f}")
    print(f"P90 - P10 span    : INR {span:.2f} (target >= INR 25.00)")
    print(f"At floor (INR 35) : {at_floor:.2f}% (target < 5.00%)")
    print(f"At ceil (INR 110) : {at_ceil:.2f}% (target < 5.00%)")

    print("\nSingle-variable sensitivity (baseline: risk=50, income=500, hours=7, clean=0):")
    for r in (10, 50, 90):
        p = calculate_v2_premium(risk_score=r, checked_income=500, hours_per_day=7, clean_weeks_streak=0)
        print(f"  Risk={r:>2}  -> INR {p.total_premium}")
    for inc in (200, 500, 1000):
        p = calculate_v2_premium(risk_score=50, checked_income=inc, hours_per_day=7, clean_weeks_streak=0)
        print(f"  Income={inc:>4} -> INR {p.total_premium}")
    for hrs in (3, 7, 11):
        p = calculate_v2_premium(risk_score=50, checked_income=500, hours_per_day=hrs, clean_weeks_streak=0)
        print(f"  Hours={hrs:>2} -> INR {p.total_premium}")

    ok = span >= 25.0 and at_floor < 5.0 and at_ceil < 5.0
    print("\nTargets met:", "YES" if ok else "NO")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
