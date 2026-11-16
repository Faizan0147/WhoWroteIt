
import ast
import io
import keyword
import re
import tokenize
import joblib
import numpy as np
import pandas as pd

from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


# ============================================================
# 1. PATHS AND CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    ROOT
    / "data"
    / "processed"
    / "train_deduplicated_exact_code.csv"
)

FEATURES_OUTPUT = (
    ROOT
    / "data"
    / "processed"
    / "train_whodunit_features.csv"
)

FOLD_RESULTS_OUTPUT = (
    ROOT
    / "data"
    / "processed"
    / "whodunit_fold_results.csv"
)

MODEL_OUTPUT = (
    ROOT
    / "models"
    / "whodunit_model.joblib"
)

RANDOM_STATE = 42

FIXED_THRESHOLDS = [0.47, 0.60]


# Four selected original features
ORIGINAL_FEATURES = [
    "character_count",
    "whitespace_ratio",
    "average_identifier_length",
    "function_count",
]


# Seventeen advanced features
ADVANCED_FEATURES = [
    "full_comment_lines",
    "inline_comments",
    "comment_ratio",
    "blank_ratio",
    "avg_line_len",
    "max_line_len",
    "long_names",
    "snake_names",
    "single_char_names",
    "uniq_id_ratio",
    "return_count",
    "list_comp",
    "indent4",
    "trailing_ws",
    "spaced_ops",
    "compact_ops",
    "has_docstring",
]

NUMERIC_FEATURES = ORIGINAL_FEATURES + ADVANCED_FEATURES


# ============================================================
# 2. TOKENIZATION HELPERS
# ============================================================

from WhoWroteIt_ML_Final.src.features.advanced_features import extract_advanced_features


# ============================================================
# 4. MODEL PIPELINE
# ============================================================

def make_model():

    numeric_transformer = Pipeline(
        steps=[
            (
                "scaler",
                StandardScaler(),
            )
        ]
    )

    text_transformer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(2, 5),
        max_features=60000,
        sublinear_tf=True,
    )

    preprocessor = ColumnTransformer(
        transformers=[

            (
                "numeric",
                numeric_transformer,
                NUMERIC_FEATURES,
            ),

            (
                "text",
                text_transformer,
                "function_code",
            ),

        ]
    )

    model = LogisticRegression(
        C=1.0,
        class_weight="balanced",
        max_iter=5000,
        solver="liblinear",
        random_state=RANDOM_STATE,
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", model),
        ]
    )

    return pipeline


# ============================================================
# 5. THRESHOLD SELECTION
# ============================================================

def choose_threshold(y_true, probabilities):

    best_threshold = 0.50
    best_f1 = -1.0

    for threshold in np.arange(
        0.10,
        0.91,
        0.01,
    ):

        predictions = (
            probabilities >= threshold
        ).astype(int)

        score = f1_score(
            y_true,
            predictions,
            zero_division=0,
        )

        if score > best_f1:

            best_f1 = score
            best_threshold = threshold

        elif np.isclose(score, best_f1):

            # Prefer threshold closer to 0.50
            if abs(threshold - 0.50) < abs(
                best_threshold - 0.50
            ):

                best_threshold = threshold

    return round(float(best_threshold), 2), best_f1


# ============================================================
# 6. GENERATE INNER OOF PROBABILITIES
# ============================================================

def generate_inner_oof_probabilities(
    X,
    y,
    groups,
    n_splits=4,
):

    splitter = StratifiedGroupKFold(
        n_splits=n_splits,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    probabilities = np.zeros(len(y))

    for train_idx, valid_idx in splitter.split(
        X,
        y,
        groups,
    ):

        X_train = X.iloc[train_idx]
        X_valid = X.iloc[valid_idx]

        y_train = y.iloc[train_idx]

        model = make_model()

        model.fit(
            X_train,
            y_train,
        )

        fold_probabilities = model.predict_proba(
            X_valid
        )[:, 1]

        probabilities[valid_idx] = (
            fold_probabilities
        )

    return probabilities


# ============================================================
# 7. METRICS REPORT
# ============================================================

def print_metrics(
    name,
    y_true,
    predictions,
    probabilities=None,
):

    print(f"\n{name}")
    print("-" * 65)

    print(
        "Accuracy:",
        round(
            accuracy_score(y_true, predictions),
            4,
        ),
    )

    print(
        "Balanced Accuracy:",
        round(
            balanced_accuracy_score(
                y_true,
                predictions,
            ),
            4,
        ),
    )

    print(
        "AI Precision:",
        round(
            precision_score(
                y_true,
                predictions,
                zero_division=0,
            ),
            4,
        ),
    )

    print(
        "AI Recall:",
        round(
            recall_score(
                y_true,
                predictions,
                zero_division=0,
            ),
            4,
        ),
    )

    print(
        "AI F1:",
        round(
            f1_score(
                y_true,
                predictions,
                zero_division=0,
            ),
            4,
        ),
    )

    if probabilities is not None:

        print(
            "ROC-AUC:",
            round(
                roc_auc_score(
                    y_true,
                    probabilities,
                ),
                4,
            ),
        )

    print("Confusion Matrix:")

    print(
        confusion_matrix(
            y_true,
            predictions,
        )
    )


# ============================================================
# 8. NESTED GROUPED CROSS-VALIDATION
# ============================================================

def run_nested_grouped_cv(df):

    X = df[
        NUMERIC_FEATURES + ["function_code"]
    ].copy()

    y = df["label"].astype(int)

    groups = df["problem_id"].astype(str)

    outer_cv = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    # Outer OOF predictions using fold-specific thresholds
    oof_predictions_tuned = np.zeros(
        len(df),
        dtype=int,
    )

    # Fixed threshold predictions
    oof_predictions_047 = np.zeros(
        len(df),
        dtype=int,
    )

    oof_predictions_060 = np.zeros(
        len(df),
        dtype=int,
    )

    # Outer OOF probabilities
    oof_probabilities = np.zeros(
        len(df),
        dtype=float,
    )

    fold_results = []

    print("\nNESTED GROUPED CROSS-VALIDATION")
    print("=" * 70)

    for fold, (train_idx, valid_idx) in enumerate(
        outer_cv.split(X, y, groups),
        start=1,
    ):

        print(f"\nOUTER FOLD {fold}/5")
        print("-" * 65)

        X_train = X.iloc[train_idx]
        X_valid = X.iloc[valid_idx]

        y_train = y.iloc[train_idx]
        y_valid = y.iloc[valid_idx]

        groups_train = groups.iloc[train_idx]

        # ----------------------------------------------------
        # Inner CV: select threshold using training data only
        # ----------------------------------------------------

        inner_probabilities = (
            generate_inner_oof_probabilities(
                X_train.reset_index(drop=True),
                y_train.reset_index(drop=True),
                groups_train.reset_index(drop=True),
                n_splits=4,
            )
        )

        best_threshold, inner_f1 = choose_threshold(
            y_train.to_numpy(),
            inner_probabilities,
        )

        print(
            "Selected inner threshold:",
            best_threshold,
        )

        print(
            "Inner CV F1:",
            round(inner_f1, 4),
        )

        # ----------------------------------------------------
        # Train outer model
        # ----------------------------------------------------

        model = make_model()

        model.fit(
            X_train,
            y_train,
        )

        probabilities = model.predict_proba(
            X_valid
        )[:, 1]

        # Fold-specific tuned threshold
        tuned_predictions = (
            probabilities >= best_threshold
        ).astype(int)

        # Fixed threshold 0.47
        predictions_047 = (
            probabilities >= 0.47
        ).astype(int)

        # Fixed threshold 0.60
        predictions_060 = (
            probabilities >= 0.60
        ).astype(int)

        # ----------------------------------------------------
        # Save outer OOF predictions
        # ----------------------------------------------------

        oof_probabilities[valid_idx] = probabilities

        oof_predictions_tuned[valid_idx] = (
            tuned_predictions
        )

        oof_predictions_047[valid_idx] = (
            predictions_047
        )

        oof_predictions_060[valid_idx] = (
            predictions_060
        )

        outer_f1 = f1_score(
            y_valid,
            tuned_predictions,
            zero_division=0,
        )

        outer_auc = roc_auc_score(
            y_valid,
            probabilities,
        )

        print(
            "Outer tuned F1:",
            round(outer_f1, 4),
        )

        print(
            "Outer ROC-AUC:",
            round(outer_auc, 4),
        )

        fold_results.append({

            "fold": fold,

            "threshold": best_threshold,

            "inner_f1": inner_f1,

            "outer_f1": outer_f1,

            "outer_roc_auc": outer_auc,

            "outer_accuracy": accuracy_score(
                y_valid,
                tuned_predictions,
            ),

        })

    # ========================================================
    # THRESHOLD COMPARISON
    # ========================================================

    print("\n\nTHRESHOLD COMPARISON")
    print("=" * 70)

    print_metrics(
        "FIXED THRESHOLD: 0.47",
        y,
        oof_predictions_047,
        oof_probabilities,
    )

    print_metrics(
        "FIXED THRESHOLD: 0.60",
        y,
        oof_predictions_060,
        oof_probabilities,
    )

    print_metrics(
        "FOLD-SPECIFIC TUNED THRESHOLDS",
        y,
        oof_predictions_tuned,
        oof_probabilities,
    )

    # --------------------------------------------------------
    # Fold threshold summary
    # --------------------------------------------------------

    fold_df = pd.DataFrame(fold_results)

    print("\nFOLD THRESHOLD SUMMARY")
    print("=" * 70)

    print(
        fold_df[
            [
                "fold",
                "threshold",
                "inner_f1",
                "outer_f1",
                "outer_roc_auc",
            ]
        ].to_string(index=False)
    )

    print(
        "\nMean fold threshold:",
        round(
            fold_df["threshold"].mean(),
            4,
        ),
    )

    return fold_df


# ============================================================
# 9. FINAL FULL-DATA OOF PROBABILITIES
# ============================================================

def generate_final_oof_probabilities(df):

    X = df[
        NUMERIC_FEATURES + ["function_code"]
    ].copy()

    y = df["label"].astype(int)

    groups = df["problem_id"].astype(str)

    cv = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    probabilities = np.zeros(
        len(df),
        dtype=float,
    )

    print("\nFINAL DEPLOYMENT THRESHOLD SELECTION")
    print("=" * 70)

    for fold, (train_idx, valid_idx) in enumerate(
        cv.split(X, y, groups),
        start=1,
    ):

        model = make_model()

        model.fit(
            X.iloc[train_idx],
            y.iloc[train_idx],
        )

        probabilities[valid_idx] = (
            model.predict_proba(
                X.iloc[valid_idx]
            )[:, 1]
        )

        print(
            f"OOF fold {fold}/5 completed"
        )

    final_threshold, final_f1 = choose_threshold(
        y.to_numpy(),
        probabilities,
    )

    print(
        "\nFinal deployment threshold:",
        final_threshold,
    )

    print(
        "OOF F1 at selected threshold:",
        round(final_f1, 4),
    )

    return final_threshold


# ============================================================
# 10. MAIN
# ============================================================

def main():

    print("\nWHO WROTE IT - TFIDF MODEL")
    print("=" * 70)

    # --------------------------------------------------------
    # Load dataset
    # --------------------------------------------------------

    if not DATA_PATH.exists():

        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    print(
        "\nRows before deduplication:",
        len(df),
    )

    # --------------------------------------------------------
    # Remove exact duplicate code defensively
    # --------------------------------------------------------

    df = df.drop_duplicates(
        subset=["function_code"],
        keep="first",
    ).copy()

    print(
        "Rows after deduplication:",
        len(df),
    )

    # --------------------------------------------------------
    # Remove missing essential values
    # --------------------------------------------------------

    df = df.dropna(
        subset=[
            "function_code",
            "label",
            "problem_id",
        ]
    ).copy()

    df["function_code"] = (
        df["function_code"].astype(str)
    )

    df["label"] = df["label"].astype(int)

    # Remove line_number if present
    if "line_number" in df.columns:

        df = df.drop(
            columns=["line_number"]
        )

    # --------------------------------------------------------
    # Check required original features
    # --------------------------------------------------------

    missing_features = [
        feature
        for feature in ORIGINAL_FEATURES
        if feature not in df.columns
    ]

    if missing_features:

        raise ValueError(
            "Missing original features: "
            + str(missing_features)
        )

    # --------------------------------------------------------
    # Extract advanced features
    # --------------------------------------------------------

    print("\nExtracting 17 advanced features...")

    advanced_df = pd.DataFrame(
        df["function_code"].apply(
            extract_advanced_features
        ).tolist(),
        index=df.index,
    )

    for column in ADVANCED_FEATURES:

        df[column] = advanced_df[column]

    # --------------------------------------------------------
    # Numeric cleanup
    # --------------------------------------------------------

    for column in NUMERIC_FEATURES:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        df[column] = df[column].replace(
            [np.inf, -np.inf],
            np.nan,
        )

        median_value = df[column].median()

        if pd.isna(median_value):
            median_value = 0.0

        df[column] = df[column].fillna(
            median_value
        )

    # --------------------------------------------------------
    # Final dataset information
    # --------------------------------------------------------

    print("\nDATASET INFORMATION")
    print("=" * 70)

    print("Final rows:", len(df))

    print(
        "Handcrafted feature count:",
        len(NUMERIC_FEATURES),
    )

    print(
        "Original features retained:",
        ORIGINAL_FEATURES,
    )

    print(
        "Advanced features extracted:",
        len(ADVANCED_FEATURES),
    )

    print(
        "Exact duplicates remaining:",
        df["function_code"].duplicated().sum(),
    )

    print(
        "line_number in saved dataset:",
        "line_number" in df.columns,
    )

    print("\nClass distribution:")

    print(
        df["label"].value_counts().sort_index()
    )

    print("\nAdvanced feature unique values:")

    print(
        df[ADVANCED_FEATURES]
        .nunique()
        .to_string()
    )

    # --------------------------------------------------------
    # Save extracted feature dataset
    # --------------------------------------------------------

    FEATURES_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(
        FEATURES_OUTPUT,
        index=False,
    )

    print(
        "\nFeature dataset saved:",
        FEATURES_OUTPUT,
    )

    # --------------------------------------------------------
    # Nested grouped cross-validation
    # --------------------------------------------------------

    fold_df = run_nested_grouped_cv(df)

    fold_df.to_csv(
        FOLD_RESULTS_OUTPUT,
        index=False,
    )

    print(
        "\nFold results saved:",
        FOLD_RESULTS_OUTPUT,
    )

    # --------------------------------------------------------
    # Select final deployment threshold
    # --------------------------------------------------------

    final_threshold = (
        generate_final_oof_probabilities(df)
    )

    # --------------------------------------------------------
    # Train final model on all available training data
    # --------------------------------------------------------

    print("\nTRAINING FINAL MODEL")
    print("=" * 70)

    X = df[
        NUMERIC_FEATURES + ["function_code"]
    ].copy()

    y = df["label"].astype(int)

    final_model = make_model()

    final_model.fit(
        X,
        y,
    )

    # --------------------------------------------------------
    # Save complete model bundle
    # --------------------------------------------------------

    MODEL_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    model_bundle = {

        "pipeline": final_model,

        "threshold": final_threshold,

        "numeric_features": NUMERIC_FEATURES,

        "original_features": ORIGINAL_FEATURES,

        "advanced_features": ADVANCED_FEATURES,

        "text_column": "function_code",

        "label_mapping": {
            0: "Human",
            1: "AI",
        },

        "tfidf_settings": {
            "analyzer": "char",
            "ngram_range": (2, 5),
            "max_features": 60000,
            "sublinear_tf": True,
        },

        "threshold_method": (
            "5-fold StratifiedGroupKFold OOF "
            "F1 optimization"
        ),

    }

    joblib.dump(
        model_bundle,
        MODEL_OUTPUT,
    )

    print(
        "\nFinal model saved:",
        MODEL_OUTPUT,
    )

    print(
        "\nSaved deployment threshold:",
        final_threshold,
    )

    print("\nPROCESS COMPLETED SUCCESSFULLY")


if __name__ == "__main__":

    main()

