"""
Threshold optimisation.

The model outputs a probability that code is AI-written. The threshold is the
cut-off: probability >= threshold -> "AI", otherwise "Human".

Method (same as the old model):
  1. Split the training rows into 5 grouped folds. For each fold, train on the
     other 4 and predict the held-out fold, so every training row gets an
     "out-of-fold" probability from a model that never saw it.
  2. Try every threshold from 0.10 to 0.90 in steps of 0.01 and keep the one
     with the best AI F1 score (ties: the one closest to 0.50).

The test set is never used here.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold

from src import config


def choose_threshold(y_true, probabilities):
    """Best threshold by AI F1 (unchanged from the old model)."""
    best_threshold = 0.50
    best_f1 = -1.0
    for threshold in np.arange(0.10, 0.91, 0.01):
        predictions = (probabilities >= threshold).astype(int)
        score = f1_score(y_true, predictions, zero_division=0)
        if score > best_f1:
            best_f1 = score
            best_threshold = threshold
        elif np.isclose(score, best_f1):
            # Prefer threshold closer to 0.50
            if abs(threshold - 0.50) < abs(best_threshold - 0.50):
                best_threshold = threshold
    return round(float(best_threshold), 2), best_f1


def out_of_fold_probabilities(make_model, X, y, groups, n_splits):
    """Every row's AI probability from a model trained without its fold."""
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True,
                                    random_state=config.RANDOM_STATE)
    probabilities = np.zeros(len(y))
    for fold, (train_idx, valid_idx) in enumerate(
            splitter.split(X, y, groups), start=1):
        model = make_model().fit(X.iloc[train_idx], y.iloc[train_idx])
        probabilities[valid_idx] = model.predict_proba(X.iloc[valid_idx])[:, 1]
        print(f"  threshold fold {fold}/{n_splits} done", flush=True)
    return probabilities


def threshold_table(y_true, probabilities):
    """Precision / recall / F1 at every candidate threshold (for the report)."""
    rows = []
    for t in np.round(np.arange(0.10, 0.91, 0.01), 2):
        pred = (probabilities >= t).astype(int)
        rows.append({
            "threshold": float(t),
            "accuracy": accuracy_score(y_true, pred),
            "balanced_accuracy": balanced_accuracy_score(y_true, pred),
            "ai_precision": precision_score(y_true, pred, zero_division=0),
            "ai_recall": recall_score(y_true, pred, zero_division=0),
            "ai_f1": f1_score(y_true, pred, zero_division=0),
            "human_recall": recall_score(y_true, pred, pos_label=0,
                                         zero_division=0),
        })
    return pd.DataFrame(rows)
