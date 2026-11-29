import numpy as np
import pandas as pd
import pytest

from fraud_engine.layers.temporal import calculate_burst_ratio, flag_claims, score_claims


def test_normal_claiming_gets_low_score():
    df = pd.DataFrame({
        "claims_this_week": [1],
        "claims_prev_90d": [3],
    })
    scores = score_claims(df)
    assert scores.iloc[0] == 0.0


def test_burst_claiming_gets_high_score():
    df = pd.DataFrame({
        "claims_this_week": [6],
        "claims_prev_90d": [0],
    })
    scores = score_claims(df)
    assert scores.iloc[0] >= 75.0
    flags = flag_claims(df)
    assert bool(flags.iloc[0]) is True


def test_invalid_inputs_return_nan():
    df = pd.DataFrame({
        "claims_this_week": [np.nan, -1],
        "claims_prev_90d": [5, np.nan],
    })
    scores = score_claims(df)
    assert np.isnan(scores.iloc[0])
    assert np.isnan(scores.iloc[1])


def test_score_range_bounded():
    df = pd.DataFrame({
        "claims_this_week": [0, 1, 2, 5, 10, 20],
        "claims_prev_90d": [10, 5, 2, 1, 0, 0],
    })
    scores = score_claims(df)
    assert scores.min() >= 0.0
    assert scores.max() <= 100.0
