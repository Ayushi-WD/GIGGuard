"""Evaluation suite for the Fraud Engine.

Measures:
- Precision, Recall, F1 score
- Confusion matrix
- Performance breakdown by fraud type
- Comparison against the "always genuine" baseline
- 5-fold cross-validation
- Writes results to fraud_report.json
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import KFold

from fraud_engine.generate_data import DEFAULT_DIR, generate_dataset
from fraud_engine.scorer import FraudScorer, extract_features

REPORT_PATH = Path(__file__).resolve().parent / "fraud_report.json"


def run_evaluation():
    print("Generating / loading synthetic fraud dataset...")
    claims, gps, reviews = generate_dataset(n_claims=6000, fraud_rate=0.10, seed=42)
    
    print("Extracting layer features (Layers 1 to 5)...")
    X_all = extract_features(claims, gps, reviews)
    y_all = claims["is_fraud"].to_numpy()
    
    train_mask = claims["split"] == "train"
    test_mask = claims["split"] == "test"
    
    X_train, y_train = X_all[train_mask], y_all[train_mask]
    X_test, y_test = X_all[test_mask], y_all[test_mask]
    test_claims = claims[test_mask].copy()
    
    print("Training Fraud Scorer ensemble...")
    scorer = FraudScorer()
    scorer.train(X_train, y_train)
    
    # Predict scores and binary predictions on test set
    test_scores = scorer.score(X_test)
    y_pred = (test_scores >= 50.0).astype(int)
    
    # 1. Overall Metrics
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    cm = confusion_matrix(y_test, y_pred).tolist()
    
    # 2. Baseline comparison: "always genuine" predicts 0 for everything
    baseline_pred = np.zeros_like(y_test)
    baseline_acc = float(np.mean(baseline_pred == y_test))
    baseline_f1 = float(f1_score(y_test, baseline_pred, zero_division=0))
    
    # 3. Breakdown by fraud type
    test_claims["y_pred"] = y_pred
    fraud_type_breakdown = {}
    for ftype, group in test_claims.groupby("fraud_type"):
        total = len(group)
        caught = int(group["y_pred"].sum()) if ftype != "none" else int((group["y_pred"] == 0).sum())
        rate = float(caught / total) if total > 0 else 0.0
        fraud_type_breakdown[ftype] = {
            "total_samples": total,
            "correctly_classified": caught,
            "accuracy_or_recall": round(rate, 4),
        }
        
    # 4. 5-Fold Cross Validation
    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    cv_f1_scores = []
    for train_idx, val_idx in kf.split(X_all):
        s = FraudScorer()
        s.train(X_all.iloc[train_idx], y_all[train_idx])
        preds = (s.score(X_all.iloc[val_idx]) >= 50.0).astype(int)
        cv_f1_scores.append(float(f1_score(y_all[val_idx], preds, zero_division=0)))
        
    report = {
        "status": "success",
        "dataset": {
            "total_claims": len(claims),
            "train_claims": int(train_mask.sum()),
            "test_claims": int(test_mask.sum()),
            "fraud_rate": 0.10,
        },
        "overall_metrics": {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "confusion_matrix": {
                "tn": cm[0][0],
                "fp": cm[0][1],
                "fn": cm[1][0],
                "tp": cm[1][1],
            },
        },
        "baseline_always_genuine": {
            "accuracy": round(baseline_acc, 4),
            "f1_score": round(baseline_f1, 4),
        },
        "fraud_type_breakdown": fraud_type_breakdown,
        "cross_validation_5_fold": {
            "mean_f1": round(float(np.mean(cv_f1_scores)), 4),
            "std_f1": round(float(np.std(cv_f1_scores)), 4),
            "scores": [round(x, 4) for x in cv_f1_scores],
        },
        "decision_thresholds": {
            "approved": "< 30.0",
            "review": "30.0 to 60.0",
            "rejected": "> 60.0",
        },
    }
    
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2)
        
    print(f"Report written to {REPORT_PATH}")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_evaluation()
