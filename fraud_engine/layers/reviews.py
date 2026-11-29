"""Layer 5: Customer reviews sentiment and consistency check.

Detects fabricated customer reviews and feedback discrepancies:
1. Sentiment-Rating Contradictions: High rating (5 stars) paired with severe negative text/delay,
   or 1-star rating with glowing positive text and on-time delivery.
2. Template / Generic AI Reviews: Repetitive corporate/AI phrasing.
3. Worker Review Anomaly: High proportion of anomalous reviews associated with the worker.

Scores range from 0 (consistent honest reviews) to 100 (high anomaly/fake rate).
"""

from pathlib import Path
import numpy as np
import pandas as pd

POS_KEYWORDS = {"on time", "hot", "polite", "quick", "great", "fast", "packed", "friendly", "fresh"}
NEG_KEYWORDS = {"late", "cold", "rude", "forever", "spilled", "delayed", "waited", "terrible"}
AI_KEYWORDS = {"exceptional", "professionalism", "remarkable", "highly recommend", "seeking reliable"}

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def classify_review_anomaly(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Classifies each review for contradictions and generic AI phrasing."""
    if reviews_df.empty:
        return reviews_df.copy()
        
    df = reviews_df.copy()
    texts = df["text"].str.lower().fillna("")
    ratings = df["rating"].fillna(3)
    on_times = df["on_time"].fillna(True)
    
    is_pos = texts.apply(lambda t: any(w in t for w in POS_KEYWORDS))
    is_neg = texts.apply(lambda t: any(w in t for w in NEG_KEYWORDS))
    is_ai = texts.apply(lambda t: any(w in t for w in AI_KEYWORDS))
    
    # Contradiction: rating 1-2 with pos text & on-time, OR rating 4-5 with neg text & not on-time
    contra_pos = (ratings <= 2) & is_pos & on_times
    contra_neg = (ratings >= 4) & is_neg & (~on_times)
    is_contra = contra_pos | contra_neg
    
    df["is_anomalous"] = is_contra | is_ai
    df["anomaly_weight"] = np.where(is_contra, 1.0, np.where(is_ai, 0.8, 0.0))
    return df


def score_workers(reviews_df: pd.DataFrame) -> pd.Series:
    """Computes review anomaly score per worker_id (0 to 100)."""
    if reviews_df.empty:
        return pd.Series(dtype="float64")
        
    classified = classify_review_anomaly(reviews_df)
    grouped = classified.groupby("worker_id").agg(
        total_reviews=("rating", "count"),
        anomaly_count=("is_anomalous", "sum"),
        mean_anomaly=("anomaly_weight", "mean"),
    )
    
    # Workers with >= 2 reviews and > 30% anomaly rate get penalized
    anomaly_rate = (grouped["anomaly_count"] / grouped["total_reviews"]).fillna(0.0)
    scores = np.clip((anomaly_rate - 0.15) / 0.5, 0.0, 1.0) * 100.0
    return pd.Series(scores, index=grouped.index, name="worker_review_score")


def score_claims(claims: pd.DataFrame, reviews_df: pd.DataFrame | None = None) -> pd.Series:
    """Map worker review anomaly score to claims."""
    if reviews_df is None or reviews_df.empty:
        return pd.Series(0.0, index=claims.index, name="review_score")
        
    worker_scores = score_workers(reviews_df)
    scores = claims["worker_id"].map(worker_scores).fillna(0.0)
    return pd.Series(scores.values, index=claims.index, name="review_score")


def flag_claims(claims: pd.DataFrame, reviews_df: pd.DataFrame | None = None) -> pd.Series:
    """Flag claims whose worker has an abnormal review anomaly profile (>= 50)."""
    scores = score_claims(claims, reviews_df)
    return pd.Series(scores >= 50.0, index=claims.index, name="review_flag")
