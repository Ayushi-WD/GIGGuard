import pandas as pd
import pytest

from fraud_engine.scorer import FraudScorer, extract_features


def test_scorer_decision_thresholds():
    assert FraudScorer.classify_status(25.0) == "approved"
    assert FraudScorer.classify_status(30.0) == "review"
    assert FraudScorer.classify_status(55.0) == "review"
    assert FraudScorer.classify_status(60.0) == "review"
    assert FraudScorer.classify_status(65.0) == "rejected"
    assert FraudScorer.classify_status(95.0) == "rejected"


def test_fallback_scoring():
    scorer = FraudScorer()
    features = pd.DataFrame([{
        "weather_score": 0.0,
        "collusion_score": 0.0,
        "temporal_score": 0.0,
        "gps_score": 0.0,
        "review_score": 0.0,
    }])
    score = scorer.score(features)
    assert score.iloc[0] < 5.0  # Well below the <30 approval threshold

    high_fraud_features = pd.DataFrame([{
        "weather_score": 100.0,
        "collusion_score": 0.0,
        "temporal_score": 0.0,
        "gps_score": 0.0,
        "review_score": 0.0,
    }])
    high_score = scorer.score(high_fraud_features)
    assert high_score.iloc[0] > 60.0
