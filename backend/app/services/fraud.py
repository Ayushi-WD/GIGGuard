"""Backend fraud integration service.

Scores claims using Layers 1 to 5:
- Weather verification
- Collusion detection
- Temporal burst claiming
- GPS trajectory anomalies
- Review discrepancies

Classifies claim as:
- APPROVED (< 30): Immediately settled with a Payout.
- REVIEW (30 - 60): Enters admin review queue.
- REJECTED (> 60): Denied.
"""

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Claim, ClaimStatus, DisruptionEvent, LocationPing, Review
from fraud_engine.scorer import FraudScorer, extract_features
import pandas as pd
import numpy as np

# Cache scorer singleton
_SCORER = None


def get_scorer() -> FraudScorer:
    global _SCORER
    if _SCORER is None:
        _SCORER = FraudScorer().load()
    return _SCORER


def evaluate_and_score_claim(db: Session, claim: Claim, event: DisruptionEvent) -> float:
    """Score a claim using live database context and fraud layers."""
    now = event.detected_at or datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    quarter_ago = now - timedelta(days=90)

    # 1. Temporal signals
    claims_this_week = db.scalar(
        select(func.count(Claim.id)).where(
            Claim.worker_id == claim.worker_id,
            Claim.created_at >= week_ago,
            Claim.id != claim.id,
        )
    ) or 0
    # Add current claim
    claims_this_week += 1

    claims_prev_90d = db.scalar(
        select(func.count(Claim.id)).where(
            Claim.worker_id == claim.worker_id,
            Claim.created_at >= quarter_ago,
            Claim.created_at < week_ago,
        )
    ) or 0

    # 2. Weather signals (simulated API reading vs event measured value)
    reported_value = float(event.measured_value)
    # If source is simulated or api, simulate a realistic independent check
    api_value = reported_value if event.source == "api" else reported_value * 0.95

    # 3. GPS signals for this worker around event time
    pings = db.scalars(
        select(LocationPing)
        .where(
            LocationPing.worker_id == claim.worker_id,
            LocationPing.recorded_at >= now - timedelta(hours=2),
            LocationPing.recorded_at <= now + timedelta(hours=2),
        )
        .order_by(LocationPing.recorded_at)
    ).all()

    gps_rows = []
    if pings:
        for idx, p in enumerate(pings):
            gps_rows.append({
                "claim_id": str(claim.id),
                "step": idx,
                "minute": float(idx),
                "lat": p.latitude,
                "lon": p.longitude,
            })
    gps_df = pd.DataFrame(gps_rows)

    # 4. Reviews for this worker
    reviews = db.scalars(
        select(Review).where(Review.worker_id == claim.worker_id)
    ).all()
    review_rows = []
    for r in reviews:
        review_rows.append({
            "worker_id": str(claim.worker_id),
            "rating": r.rating,
            "text": r.text,
            "on_time": r.on_time,
        })
    reviews_df = pd.DataFrame(review_rows)

    # Build claim dataframe for feature extraction
    end_lat = pings[-1].latitude if pings else 19.0760
    end_lon = pings[-1].longitude if pings else 72.8777
    claim_df = pd.DataFrame([{
        "claim_id": str(claim.id),
        "worker_id": str(claim.worker_id),
        "city": event.city,
        "event_id": str(event.id),
        "disruption_type": event.disruption_type.value,
        "event_hour": float(now.hour),
        "reported_value": reported_value,
        "api_value": api_value,
        "claims_prev_90d": claims_prev_90d,
        "claims_this_week": claims_this_week,
        "end_lat": end_lat,
        "end_lon": end_lon,
    }])

    scorer = get_scorer()
    feats = extract_features(claim_df, gps_df, reviews_df)
    score_series = scorer.score(feats)
    score = float(score_series.iloc[0]) if not score_series.empty else 0.0

    return score
