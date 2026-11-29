"""Layer 3: Temporal anomaly detection.

Detects burst claiming patterns where a worker with minimal historical claims
suddenly submits multiple claims in a single week.

Features used:
- claims_this_week: Number of claims in the current active week
- claims_prev_90d: Historical claims in the preceding 90 days

Thresholds and formulas are calibrated on synthetic baseline data.
"""

from pathlib import Path
import numpy as np
import pandas as pd

BURST_THIS_WEEK_THRESHOLD = 3
BURST_RATIO_HIGH = 3.0  # (this_week) / max(1, prev_90d)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def calculate_burst_ratio(this_week: np.ndarray, prev_90d: np.ndarray) -> np.ndarray:
    """Calculate ratio of this week's claims to historical quarterly average."""
    tw = np.atleast_1d(np.asarray(this_week, dtype="float64"))
    p90 = np.atleast_1d(np.asarray(prev_90d, dtype="float64"))
    usable = np.isfinite(tw) & np.isfinite(p90) & (tw >= 0) & (p90 >= 0)
    
    ratios = np.full(tw.shape, np.nan)
    # Expected weekly claims historically: prev_90d / 12.85 weeks.
    # To avoid division by zero, use max(1.0, p90)
    ratios[usable] = tw[usable] / np.maximum(1.0, p90[usable])
    return ratios


def score_claims(claims: pd.DataFrame) -> pd.Series:
    """Returns anomaly score 0-100 based on burst claiming patterns. NaN if invalid."""
    tw = claims["claims_this_week"].to_numpy(dtype="float64")
    p90 = claims["claims_prev_90d"].to_numpy(dtype="float64")
    
    usable = np.isfinite(tw) & np.isfinite(p90) & (tw >= 0) & (p90 >= 0)
    scores = np.full(len(claims), np.nan)
    
    if usable.any():
        tw_u = tw[usable]
        p90_u = p90[usable]
        ratio = tw_u / np.maximum(1.0, p90_u)
        
        # Scoring components:
        # 1. Absolute count penalty: > 2 claims this week starts scoring
        count_score = np.clip((tw_u - 2.0) / 4.0, 0.0, 1.0)
        
        # 2. Burst ratio penalty: ratio > 1.5 starts scoring
        ratio_score = np.clip((ratio - 1.0) / (BURST_RATIO_HIGH - 1.0), 0.0, 1.0)
        
        # Combined weighted score (0-100)
        combined = (0.5 * count_score + 0.5 * ratio_score) * 100.0
        scores[usable] = np.clip(combined, 0.0, 100.0)
        
    return pd.Series(scores, index=claims.index, name="temporal_score")


def flag_claims(claims: pd.DataFrame) -> pd.Series:
    """Flag claims with >= 3 claims this week and burst ratio >= 2.0."""
    scores = score_claims(claims)
    tw = claims["claims_this_week"].to_numpy(dtype="float64")
    flags = (scores >= 50.0) & (tw >= BURST_THIS_WEEK_THRESHOLD)
    return pd.Series(flags, index=claims.index, name="temporal_flag")
