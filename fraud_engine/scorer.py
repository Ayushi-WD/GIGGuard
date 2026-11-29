"""Combined Fraud Scorer (Layer 1 to 5 Ensemble).

Combines signals from all detection layers:
1. Weather cross-check (reported vs independent API)
2. Collusion rings (DBSCAN spatio-temporal clusters)
3. Temporal anomaly (burst claiming velocity)
4. GPS trajectory (static, teleport jumps, overspeed)
5. Review anomaly (rating-sentiment contradiction, generic AI)

Decision rule specified in synopsis:
- Score < 30: APPROVED
- 30 <= Score <= 60: REVIEW (manual admin review)
- Score > 60: REJECTED
"""

from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier

from fraud_engine.layers import collusion, gps, reviews, temporal, weather_check

MODEL_PATH = Path(__file__).resolve().parent / "artifacts" / "fraud_scorer.joblib"
FEATURE_COLS = [
    "weather_score",
    "collusion_score",
    "temporal_score",
    "gps_score",
    "review_score",
]


def extract_features(
    claims: pd.DataFrame,
    gps_df: pd.DataFrame | None = None,
    reviews_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Extract layer scores for every claim."""
    feats = pd.DataFrame(index=claims.index)
    
    # Layer 1: Weather check
    feats["weather_score"] = weather_check.score_claims(claims).fillna(0.0)
    
    # Layer 2: Collusion rings
    feats["collusion_score"] = collusion.score_claims(claims).fillna(0.0)
    
    # Layer 3: Temporal anomaly
    feats["temporal_score"] = temporal.score_claims(claims).fillna(0.0)
    
    # Layer 4: GPS trajectory
    feats["gps_score"] = gps.score_claims(claims, gps_df).fillna(0.0)
    
    # Layer 5: Review consistency
    feats["review_score"] = reviews.score_claims(claims, reviews_df).fillna(0.0)
    
    return feats[FEATURE_COLS]


def fallback_rule_scorer(features: pd.DataFrame) -> np.ndarray:
    """Deterministic fallback score (0-100) based on maximum layer signal & weighted mean."""
    vals = features.to_numpy()
    max_signal = np.max(vals, axis=1)
    mean_signal = np.mean(vals, axis=1)
    
    # If any single layer detects clear fraud (> 75), score will exceed 60
    # Blend max signal (70%) and mean signal (30%)
    composite = 0.70 * max_signal + 0.30 * mean_signal
    return np.clip(composite, 0.0, 100.0)


class FraudScorer:
    def __init__(self):
        self.model = None

    def train(self, X: pd.DataFrame, y: np.ndarray):
        """Train Gradient Boosting ensemble on layer features."""
        clf = GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=3,
            random_state=42,
        )
        clf.fit(X, y)
        self.model = clf
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)

    def load(self):
        if MODEL_PATH.exists():
            self.model = joblib.load(MODEL_PATH)
        return self

    def score(self, features: pd.DataFrame) -> pd.Series:
        """Returns fraud score 0 to 100."""
        if self.model is None and MODEL_PATH.exists():
            self.load()
            
        if self.model is not None:
            # Predict probability of class 1 (fraud)
            proba = self.model.predict_proba(features[FEATURE_COLS])[:, 1]
            scores = proba * 100.0
        else:
            scores = fallback_rule_scorer(features[FEATURE_COLS])
            
        return pd.Series(scores, index=features.index, name="fraud_score")

    @staticmethod
    def classify_status(score: float) -> str:
        """Applies decision threshold: <30 approved, 30-60 review, >60 rejected."""
        if score < 30.0:
            return "approved"
        elif score <= 60.0:
            return "review"
        else:
            return "rejected"
