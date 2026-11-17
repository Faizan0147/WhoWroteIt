
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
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


def main():
    print("\nPREDICTION ERROR ANALYSIS")
    print("=" * 70)

    df = pd.read_csv(DATA_PATH).reset_index(drop=True)

    X = df[FEATURES]
    y = df["label"].astype(int)
    groups = df["problem_id"]

    if groups.isna().any():
        raise ValueError("Missing problem_id values found.")

    cv = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    )

    all_predictions = []
    summary_rows = []

    for model_name, model in get_models().items():

        print("\n" + "=" * 70)
        print("MODEL:", model_name)
        print("=" * 70)

        predictions = np.zeros(len(df), dtype=int)
        probabilities = np.zeros(len(df), dtype=float)

        for fold, (train_idx, valid_idx) in enumerate(
            cv.split(X, y, groups),
            start=1,
        ):
            X_train = X.iloc[train_idx]
            y_train = y.iloc[train_idx]

            X_valid = X.iloc[valid_idx]

            fold_model = get_models()[model_name]
            fold_model.fit(X_train, y_train)

            fold_probabilities = (
                fold_model.predict_proba(X_valid)[:, 1]
            )

            fold_predictions = (
                fold_probabilities >= 0.50
            ).astype(int)

            probabilities[valid_idx] = fold_probabilities
            predictions[valid_idx] = fold_predictions

            print(
                f"Fold {fold} completed | "
                f"Validation samples: {len(valid_idx)}"
            )

        tn, fp, fn, tp = confusion_matrix(
            y,
            predictions,
            labels=[0, 1],
        ).ravel()

        print("\nOUT-OF-FOLD RESULTS")
        print("-" * 50)
        print("Accuracy:", round(accuracy_score(y, predictions), 4))
        print("Balanced Accuracy:", round(
            balanced_accuracy_score(y, predictions), 4
        ))
        print("AI Precision:", round(
            precision_score(y, predictions, zero_division=0), 4
        ))
        print("AI Recall:", round(
            recall_score(y, predictions, zero_division=0), 4
        ))
        print("AI F1:", round(
            f1_score(y, predictions, zero_division=0), 4
        ))

        print("\nCONFUSION MATRIX")
        print("[[TN, FP], [FN, TP]]")
        print(confusion_matrix(y, predictions, labels=[0, 1]))

        print("\nCLASSIFICATION REPORT")
        print(classification_report(
            y,
            predictions,
            target_names=["Human", "AI"],
            zero_division=0,
        ))

        model_output = df[
        ["label", "problem_id", "function_code"]
            ].copy()

        model_output["sample_index"] = df.index
        model_output["model"] = model_name
        model_output["probability_ai"] = probabilities
        model_output["prediction"] = predictions

        model_output["error_type"] = np.select(
    [
        (y == 0) & (predictions == 0),
        (y == 0) & (predictions == 1),
        (y == 1) & (predictions == 0),
        (y == 1) & (predictions == 1),
    ],
    ["TN", "FP", "FN", "TP"],
    default="UNKNOWN",
)

        for feature in FEATURES:
            model_output[feature] = df[feature]

        all_predictions.append(model_output)

        summary_rows.append({
            "model": model_name,
            "TN": tn,
            "FP": fp,
            "FN": fn,
            "TP": tp,
            "accuracy": accuracy_score(y, predictions),
            "precision": precision_score(
                y, predictions, zero_division=0
            ),
            "recall": recall_score(
                y, predictions, zero_division=0
            ),
            "f1": f1_score(
                y, predictions, zero_division=0
            ),
            "balanced_accuracy": balanced_accuracy_score(
                y, predictions
            ),
        })

    predictions_df = pd.concat(
        all_predictions,
        ignore_index=True,
    )

    summary_df = pd.DataFrame(summary_rows)

    # Average feature values for each error category.
    feature_rows = []

    for model_name in predictions_df["model"].unique():
        model_df = predictions_df[
            predictions_df["model"] == model_name
        ]

        for error_type in ["TN", "FP", "FN", "TP"]:
            subset = model_df[
                model_df["error_type"] == error_type
            ]

            if len(subset) == 0:
                continue

            row = {
                "model": model_name,
                "error_type": error_type,
                "sample_count": len(subset),
            }

            for feature in FEATURES:
                row[feature] = subset[feature].mean()

            feature_rows.append(row)

    feature_summary_df = pd.DataFrame(feature_rows)

    # Identify problem groups with the most classification errors.
    group_rows = []

    for model_name in predictions_df["model"].unique():
        model_df = predictions_df[
            predictions_df["model"] == model_name
        ]

        grouped = model_df.groupby("problem_id")

        for problem_id, group in grouped:
            errors = int(
                (group["prediction"] != group["label"]).sum()
            )

            if errors > 0:
                group_rows.append({
                    "model": model_name,
                    "problem_id": problem_id,
                    "samples": len(group),
                    "errors": errors,
                    "error_rate": errors / len(group),
                })

    group_summary_df = pd.DataFrame(group_rows)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    predictions_path = (
        OUTPUT_DIR / "oof_error_predictions.csv"
    )
    summary_path = (
        OUTPUT_DIR / "oof_error_model_summary.csv"
    )
    features_path = (
        OUTPUT_DIR / "oof_error_feature_summary.csv"
    )
    groups_path = (
        OUTPUT_DIR / "oof_error_problem_groups.csv"
    )

    predictions_df.to_csv(predictions_path, index=False)
    summary_df.to_csv(summary_path, index=False)
    feature_summary_df.to_csv(features_path, index=False)
    group_summary_df.to_csv(groups_path, index=False)

    print("\n\nERROR CATEGORY COUNTS")
    print("=" * 70)

    for model_name in predictions_df["model"].unique():
        print("\n", model_name)

        print(
            predictions_df[
                predictions_df["model"] == model_name
            ]["error_type"].value_counts()
        )

    print("\n\nFEATURE AVERAGES BY ERROR TYPE")
    print("=" * 70)
    print(feature_summary_df.round(3).to_string(index=False))

    print("\n\nMOST ERROR-PRONE PROBLEM GROUPS")
    print("=" * 70)

    if not group_summary_df.empty:
        print(
            group_summary_df.sort_values(
                ["model", "error_rate", "errors"],
                ascending=[True, False, False],
            ).groupby("model").head(10).to_string(index=False)
        )

    print("\nFILES SAVED:")
    print(predictions_path)
    print(summary_path)
    print(features_path)
    print(groups_path)

    print("\nERROR ANALYSIS COMPLETED!")


if __name__ == "__main__":
    main()
