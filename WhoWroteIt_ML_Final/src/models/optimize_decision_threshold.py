
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[3]

DATA_PATH = ROOT / "ML" / "data" / "processed" / "train.csv"
OUTPUT_DIR = ROOT / "ML" / "data" / "processed"

FEATURES = [
    "total_lines",
    "non_empty_lines",
    "character_count",
    "function_count",
    "if_count",
    "for_count",
    "while_count",
    "comment_count",
    "identifier_count",
    "average_identifier_length",
    "keyword_count",
    "operator_count",
    "whitespace_ratio",
]

OUTER_FOLDS = 5
INNER_FOLDS = 5

THRESHOLDS = np.arange(0.10, 0.91, 0.01)


def get_models():
    return {
        "LOGISTIC_REGRESSION_BALANCED": Pipeline([
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(
                C=1,
                class_weight="balanced",
                max_iter=3000,
                random_state=42,
            )),
        ]),

        "RANDOM_FOREST_AI_3": RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_split=2,
            min_samples_leaf=1,
            class_weight={0: 1, 1: 3},
            random_state=42,
            n_jobs=-1,
        ),
    }


def calculate_metrics(y_true, probabilities, threshold):
    predictions = (probabilities >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_true,
        predictions,
        labels=[0, 1],
    ).ravel()

    return {
        "threshold": round(float(threshold), 3),
        "accuracy": accuracy_score(y_true, predictions),
        "balanced_accuracy": balanced_accuracy_score(
            y_true, predictions
        ),
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_true, predictions, zero_division=0
        ),
        "TN": tn,
        "FP": fp,
        "FN": fn,
        "TP": tp,
    }


def select_threshold(y_true, probabilities):
    best_threshold = 0.50
    best_f1 = -1
    best_precision = -1

    for threshold in THRESHOLDS:
        metrics = calculate_metrics(
            y_true, probabilities, threshold
        )

        current_f1 = metrics["f1"]
        current_precision = metrics["precision"]

        # Maximize F1. If tied, prefer higher precision.
        if (
            current_f1 > best_f1
            or (
                np.isclose(current_f1, best_f1)
                and current_precision > best_precision
            )
        ):
            best_f1 = current_f1
            best_precision = current_precision
            best_threshold = threshold

    return float(best_threshold)


def get_oof_probabilities(
    model,
    X,
    y,
    groups,
    inner_cv,
):
    probabilities = np.zeros(len(y), dtype=float)

    for inner_train_idx, inner_valid_idx in inner_cv.split(
        X, y, groups
    ):
        X_inner_train = X.iloc[inner_train_idx]
        y_inner_train = y.iloc[inner_train_idx]

        X_inner_valid = X.iloc[inner_valid_idx]

        inner_model = get_models()[model]
        inner_model.fit(X_inner_train, y_inner_train)

        probabilities[inner_valid_idx] = (
            inner_model.predict_proba(X_inner_valid)[:, 1]
        )

    return probabilities


def main():
    print("\nDECISION THRESHOLD OPTIMIZATION")
    print("=" * 65)

    df = pd.read_csv(DATA_PATH)

    X = df[FEATURES]
    y = df["label"].astype(int)
    groups = df["problem_id"]

    if groups.isna().any():
        raise ValueError(
            "Missing problem_id found. Group validation needs valid IDs."
        )

    print("Total samples:", len(df))
    print("Human samples:", int((y == 0).sum()))
    print("AI samples:", int((y == 1).sum()))
    print("Unique problem groups:", groups.nunique())

    outer_cv = StratifiedGroupKFold(
        n_splits=OUTER_FOLDS,
        shuffle=True,
        random_state=42,
    )

    fold_results = []

    for model_name in get_models().keys():
        print("\n" + "=" * 65)
        print("MODEL:", model_name)
        print("=" * 65)

        for fold, (train_idx, valid_idx) in enumerate(
            outer_cv.split(X, y, groups), start=1
        ):
            X_train = X.iloc[train_idx]
            y_train = y.iloc[train_idx]
            groups_train = groups.iloc[train_idx]

            X_valid = X.iloc[valid_idx]
            y_valid = y.iloc[valid_idx]

            inner_cv = StratifiedGroupKFold(
                n_splits=INNER_FOLDS,
                shuffle=True,
                random_state=100 + fold,
            )

            # Threshold is selected using only inner OOF predictions.
            oof_probabilities = get_oof_probabilities(
                model_name,
                X_train,
                y_train,
                groups_train,
                inner_cv,
            )

            selected_threshold = select_threshold(
                y_train,
                oof_probabilities,
            )

            # Fit on the complete outer training fold.
            final_model = get_models()[model_name]
            final_model.fit(X_train, y_train)

            # Evaluate once on the untouched outer validation fold.
            valid_probabilities = (
                final_model.predict_proba(X_valid)[:, 1]
            )

            metrics_050 = calculate_metrics(
                y_valid,
                valid_probabilities,
                0.50,
            )

            metrics_selected = calculate_metrics(
                y_valid,
                valid_probabilities,
                selected_threshold,
            )

            result = {
                "model": model_name,
                "fold": fold,
                "selected_threshold": selected_threshold,
            }

            for key, value in metrics_050.items():
                result[f"default_{key}"] = value

            for key, value in metrics_selected.items():
                result[f"optimized_{key}"] = value

            fold_results.append(result)

            print(
                f"FOLD {fold} | "
                f"Threshold: {selected_threshold:.2f} | "
                f"F1 default: {metrics_050['f1']:.4f} | "
                f"F1 optimized: {metrics_selected['f1']:.4f} | "
                f"Precision: {metrics_selected['precision']:.4f} | "
                f"Recall: {metrics_selected['recall']:.4f}"
            )

    results_df = pd.DataFrame(fold_results)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    fold_path = OUTPUT_DIR / "threshold_optimization_folds.csv"
    results_df.to_csv(fold_path, index=False)

    summary_rows = []

    for model_name, model_df in results_df.groupby("model"):
        summary_rows.append({
            "model": model_name,
            "mean_threshold": model_df[
                "selected_threshold"
            ].mean(),
            "mean_default_f1": model_df["default_f1"].mean(),
            "mean_optimized_f1": model_df["optimized_f1"].mean(),
            "mean_optimized_precision": model_df[
                "optimized_precision"
            ].mean(),
            "mean_optimized_recall": model_df[
                "optimized_recall"
            ].mean(),
            "mean_optimized_balanced_accuracy": model_df[
                "optimized_balanced_accuracy"
            ].mean(),
            "std_optimized_f1": model_df["optimized_f1"].std(),
        })

    summary_df = pd.DataFrame(summary_rows).sort_values(
        "mean_optimized_f1",
        ascending=False,
    )

    summary_path = OUTPUT_DIR / "threshold_optimization_summary.csv"
    summary_df.to_csv(summary_path, index=False)

    print("\n\nFINAL SUMMARY")
    print("=" * 90)
    print(summary_df.to_string(index=False))

    print("\nFold results saved:", fold_path)
    print("Summary saved:", summary_path)

    print("\nTHRESHOLD OPTIMIZATION COMPLETED!")


if __name__ == "__main__":
    main()

