import pandas as pd
import pytest

from fraud_engine.layers.reviews import flag_claims, score_claims, score_workers


def test_consistent_reviews_get_zero_score():
    claims = pd.DataFrame({"claim_id": ["C001"], "worker_id": ["W001"]})
    reviews = pd.DataFrame([
        {"worker_id": "W001", "rating": 5, "text": "Great on time service hot food", "on_time": True},
        {"worker_id": "W001", "rating": 4, "text": "Good quick delivery", "on_time": True},
    ])
    scores = score_claims(claims, reviews)
    assert scores.iloc[0] == 0.0


def test_contradictory_reviews_penalized():
    claims = pd.DataFrame({"claim_id": ["C002"], "worker_id": ["W002"]})
    reviews = pd.DataFrame([
        {"worker_id": "W002", "rating": 1, "text": "Very polite and quick service hot food", "on_time": True},
        {"worker_id": "W002", "rating": 5, "text": "Order arrived very late cold rude", "on_time": False},
        {"worker_id": "W002", "rating": 1, "text": "Great experience food hot and fast", "on_time": True},
    ])
    scores = score_claims(claims, reviews)
    assert scores.iloc[0] >= 50.0
    flags = flag_claims(claims, reviews)
    assert bool(flags.iloc[0]) is True
