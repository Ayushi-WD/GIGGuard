import numpy as np
import pandas as pd
import pytest

from fraud_engine.layers.gps import compute_trajectory_metrics, flag_claims, score_claims


def test_static_spoofing_gets_maximum_score():
    claims = pd.DataFrame({"claim_id": ["C001"]})
    # Static GPS: all points identical
    gps = pd.DataFrame({
        "claim_id": ["C001"] * 20,
        "step": list(range(20)),
        "lat": [19.0760] * 20,
        "lon": [72.8777] * 20,
    })
    scores = score_claims(claims, gps)
    assert scores.iloc[0] == 100.0
    flags = flag_claims(claims, gps)
    assert bool(flags.iloc[0]) is True


def test_teleport_jump_detected():
    claims = pd.DataFrame({"claim_id": ["C002"]})
    # Jump of ~20km between step 5 and 6
    lats = [19.0] * 5 + [19.2] * 15
    lons = [72.8] * 20
    gps = pd.DataFrame({
        "claim_id": ["C002"] * 20,
        "step": list(range(20)),
        "lat": lats,
        "lon": lons,
    })
    scores = score_claims(claims, gps)
    assert scores.iloc[0] == 100.0


def test_realistic_movement_gets_low_score():
    claims = pd.DataFrame({"claim_id": ["C003"]})
    # Realistic moving delivery rider (~20km/h => ~300m per minute)
    lats = [19.0 + i * 0.002 for i in range(20)]
    lons = [72.8 + i * 0.002 for i in range(20)]
    gps = pd.DataFrame({
        "claim_id": ["C003"] * 20,
        "step": list(range(20)),
        "lat": lats,
        "lon": lons,
    })
    scores = score_claims(claims, gps)
    assert scores.iloc[0] < 50.0
