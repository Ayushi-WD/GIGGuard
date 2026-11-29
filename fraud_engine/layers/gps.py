"""Layer 4: GPS trajectory and movement analysis.

Analyzes GPS point sequences (20 points per claim) to detect:
1. Static spoofing: Worker fake-reported location while remaining stationary (total distance < 50m).
2. Teleportation jumps: Physically impossible position jumps (> 5 km in 1 minute).
3. Overspeeding: Speed exceeding realistic scooter/delivery limits (> 80 km/h).

Scores range from 0 (normal realistic movement) to 100 (severe spoofing/anomaly).
"""

from pathlib import Path
import numpy as np
import pandas as pd

MAX_DELIVERY_SPEED_KMH = 80.0
TELEPORT_JUMP_KM = 5.0
STATIC_DISTANCE_THRESHOLD_KM = 0.06

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def compute_trajectory_metrics(gps_df: pd.DataFrame) -> pd.DataFrame:
    """Computes speed, jump, and distance metrics per claim_id from GPS points."""
    if gps_df.empty:
        return pd.DataFrame(columns=["claim_id", "total_dist_km", "max_jump_km", "max_speed_kmh"])
        
    sorted_df = gps_df.sort_values(["claim_id", "step"]).copy()
    
    # Calculate step distances in km
    lat1 = np.radians(sorted_df["lat"].values)
    lon1 = np.radians(sorted_df["lon"].values)
    
    # Shifted values for consecutive steps
    lat2 = np.roll(lat1, -1)
    lon2 = np.roll(lon1, -1)
    claim_same = sorted_df["claim_id"].values == np.roll(sorted_df["claim_id"].values, -1)
    claim_same[-1] = False
    
    # Haversine distance
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2.0)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2.0)**2
    c = 2.0 * np.arcsin(np.clip(np.sqrt(a), 0.0, 1.0))
    dist_km = 6371.0 * c
    
    # Zero out boundaries between different claims
    dist_km[~claim_same] = 0.0
    sorted_df["step_dist_km"] = dist_km
    
    # Speed in km/h (1 minute per step = 1/60 hour)
    sorted_df["step_speed_kmh"] = dist_km * 60.0
    
    # Aggregate per claim
    grouped = sorted_df[claim_same].groupby("claim_id")
    agg = grouped.agg(
        total_dist_km=("step_dist_km", "sum"),
        max_jump_km=("step_dist_km", "max"),
        max_speed_kmh=("step_speed_kmh", "max"),
    ).reset_index()
    
    return agg


def score_claims(claims: pd.DataFrame, gps_df: pd.DataFrame | None = None) -> pd.Series:
    """Return GPS anomaly scores (0 to 100) per claim."""
    if gps_df is None or gps_df.empty:
        return pd.Series(np.nan, index=claims.index, name="gps_score")
        
    metrics = compute_trajectory_metrics(gps_df)
    merged = claims.merge(metrics, on="claim_id", how="left")
    
    scores = np.zeros(len(merged), dtype="float64")
    
    # 1. Static spoofing: total distance < 0.06 km
    static_mask = merged["total_dist_km"].fillna(999.0) < STATIC_DISTANCE_THRESHOLD_KM
    scores[static_mask] = 100.0
    
    # 2. Teleportation jumps: jump > 5km
    jump_mask = merged["max_jump_km"].fillna(0.0) >= TELEPORT_JUMP_KM
    scores[jump_mask] = 100.0
    
    # 3. Overspeeding: speeds > 80 km/h scaled to 100 at 120 km/h
    speed = merged["max_speed_kmh"].fillna(0.0).values
    speed_score = np.clip((speed - MAX_DELIVERY_SPEED_KMH) / 40.0, 0.0, 1.0) * 100.0
    scores = np.maximum(scores, speed_score)
    
    # NaN for claims without GPS data
    has_gps = merged["total_dist_km"].notna().values
    scores[~has_gps] = np.nan
    
    return pd.Series(scores, index=claims.index, name="gps_score")


def flag_claims(claims: pd.DataFrame, gps_df: pd.DataFrame | None = None) -> pd.Series:
    """True if GPS metrics indicate spoofing (static, teleport, or severe overspeed)."""
    scores = score_claims(claims, gps_df)
    return pd.Series(scores >= 75.0, index=claims.index, name="gps_flag")
