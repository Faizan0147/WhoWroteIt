
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "ML" / "data" / "processed"

DATASETS = {
    "ORIGINAL": DATA_DIR / "train.csv",
    "DEDUPLICATED": DATA_DIR / "train_deduplicated_exact_code.csv",
}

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


def evaluate_dataset(dataset_name, data_path):
    print("\n" + "=" * 75)
    print("DATASET:", dataset_name)
    print("=" * 75)

    df = pd.read_csv(data_path).reset_index(drop=True)

    required_columns = FEATURES + [
        "label", "problem_id", "function_code"
    ]

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(f"Missing columns: {missing_columns}")

    if df["problem_id"].isna().any():
        raise ValueError("Missing problem_id values found.")

    if df["function_code"].isna().any():
        raise ValueError("Missing function_code values found.")

    if not set(df["label"].unique()).issubset({0, 1}):
        raise ValueError("Unexpected label values found.")

    duplicate_count = df.duplicated(
        subset=["function_code"]
    ).sum()

    if dataset_name == "DEDUPLICATED" and duplicate_count != 0:
        raise ValueError(
            f"Deduplicated dataset still has {duplicate_count} duplicates."
        )

    X = df[FEATURES]
    y = df["label"].astype(int)
    groups = df["problem_id"]

    print("Dataset shape:", df.shape)
    print("Human samples:", int((y == 0).sum()))
    print("AI samples:", int((y == 1).sum()))
    print("Problem groups:", groups.nunique())
    print("Exact duplicate rows:", duplicate_count)

    cv = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    )

    summary_rows = []
    fold_rows = []

    for model_name, base_model in get_models().items():

        print("\nMODEL:", model_name)
        print("-" * 60)

        predictions = np.zeros(len(df), dtype=int)
        probabilities = np.zeros(len(df), dtype=float)

        for fold, (train_idx, valid_idx) in enumerate(
            cv.split(X, y, groups),
            start=1,
        ):
            model = clone(base_model)

            X_train = X.iloc[train_idx]
            y_train = y.iloc[train_idx]
            X_valid = X.iloc[valid_idx]
            y_valid = y.iloc[valid_idx]

            model.fit(X_train, y_train)

            fold_probabilities = model.predict_proba(X_valid)[:, 1]
            fold_predictions = (
                fold_probabilities >= 0.50
            ).astype(int)

            predictions[valid_idx] = fold_predictions
            probabilities[valid_idx] = fold_probabilities

            fold_f1 = f1_score(
                y_valid,
                fold_predictions,
                zero_division=0,
            )

            fold_rows.append({
                "dataset": dataset_name,
                "model": model_name,
                "fold": fold,
                "samples": len(valid_idx),
                "accuracy": accuracy_score(
                    y_valid, fold_predictions
                ),
                "precision": precision_score(
                    y_valid, fold_predictions, zero_division=0
                ),
                "recall": recall_score(
                    y_valid, fold_predictions, zero_division=0
                ),
                "f1": fold_f1,
                "balanced_accuracy": balanced_accuracy_score(
                    y_valid, fold_predictions
                ),
            })

            print(
                f"Fold {fold}/5 completed | "
                f"Samples: {len(valid_idx)} | "
                f"AI F1: {fold_f1:.4f}"
            )

        accuracy = accuracy_score(y, predictions)
        precision = precision_score(
            y, predictions, zero_division=0
        )
        recall = recall_score(
            y, predictions, zero_division=0
        )
        f1 = f1_score(y, predictions, zero_division=0)
        balanced_acc = balanced_accuracy_score(y, predictions)

        print("\nOUT-OF-FOLD RESULTS")
        print("Accuracy:", round(accuracy, 4))
        print("Balanced Accuracy:", round(balanced_acc, 4))
        print("AI Precision:", round(precision, 4))
        print("AI Recall:", round(recall, 4))
        print("AI F1:", round(f1, 4))

        summary_rows.append({
            "dataset": dataset_name,
            "model": model_name,
            "samples": len(df),
            "human_samples": int((y == 0).sum()),
            "ai_samples": int((y == 1).sum()),
            "problem_groups": groups.nunique(),
            "accuracy": accuracy,
            "balanced_accuracy": balanced_acc,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        })

    return summary_rows, fold_rows


def main():
    print("\nORIGINAL VS DEDUPLICATED DATASET EXPERIMENT")
    print("=" * 75)
    print("Features: Original 13")
    print("CV: StratifiedGroupKFold (5 folds)")
    print("Random state: 42")
    print("Prediction threshold: 0.50")

    all_summary = []
    all_folds = []

    for dataset_name, data_path in DATASETS.items():

        if not data_path.exists():
            raise FileNotFoundError(
                f"Dataset not found: {data_path}"
            )

        summary, folds = evaluate_dataset(
            dataset_name,
            data_path,
        )

        all_summary.extend(summary)
        all_folds.extend(folds)

    summary_df = pd.DataFrame(all_summary)
    folds_df = pd.DataFrame(all_folds)

    summary_path = (
        DATA_DIR / "original_vs_deduplicated_summary.csv"
    )
    folds_path = (
        DATA_DIR / "original_vs_deduplicated_fold_results.csv"
    )

    summary_df.to_csv(summary_path, index=False)
    folds_df.to_csv(folds_path, index=False)

    print("\n\nFINAL COMPARISON")
    print("=" * 90)

    display_columns = [
        "dataset",
        "model",
        "accuracy",
        "balanced_accuracy",
        "precision",
        "recall",
        "f1",
    ]

    print(
        summary_df[display_columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nSAVED FILES:")
    print(summary_path)
    print(folds_path)

    print("\nEXPERIMENT COMPLETED!")


if __name__ == "__main__":
    main()
