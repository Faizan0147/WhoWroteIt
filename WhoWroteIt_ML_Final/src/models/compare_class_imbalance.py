
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import (
    f1_score,
    precision_score,
    recall_score,
    balanced_accuracy_score
)

# =====================================================
# 1. LOAD TRAINING DATA
# =====================================================

train_df = pd.read_csv("ML/data/processed/train.csv")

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
    "whitespace_ratio"
]

X = train_df[FEATURES]
y = train_df["label"]
groups = train_df["problem_id"]

# =====================================================
# 2. DEFINE CLASS WEIGHT EXPERIMENTS
# =====================================================

WEIGHTS = {
    "NORMAL": None,
    "BALANCED": "balanced",
    "AI_1.5": {0: 1, 1: 1.5},
    "AI_2": {0: 1, 1: 2},
    "AI_3": {0: 1, 1: 3}
}

# =====================================================
# 3. DEFINE MODELS
# =====================================================

def get_model(model_name, class_weight):

    if model_name == "LOGISTIC_REGRESSION":
        return Pipeline([
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(
                C=1,
                max_iter=3000,
                class_weight=class_weight,
                random_state=42
            ))
        ])

    if model_name == "RANDOM_FOREST":
        return RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_split=2,
            min_samples_leaf=1,
            class_weight=class_weight,
            random_state=42,
            n_jobs=-1
        )

    if model_name == "GRADIENT_BOOSTING":
        return GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.05,
            max_depth=3,
            random_state=42
        )

# =====================================================
# 4. GROUP-BASED CROSS VALIDATION
# =====================================================

cv = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

results = []

print("\nCLASS IMBALANCE EXPERIMENT")
print("=" * 65)

for model_name in [
    "LOGISTIC_REGRESSION",
    "RANDOM_FOREST",
    "GRADIENT_BOOSTING"
]:

    for weight_name, class_weight in WEIGHTS.items():

        fold_f1 = []
        fold_precision = []
        fold_recall = []
        fold_balanced_accuracy = []

        for train_idx, val_idx in cv.split(X, y, groups):

            X_train = X.iloc[train_idx]
            X_val = X.iloc[val_idx]

            y_train = y.iloc[train_idx]
            y_val = y.iloc[val_idx]

            model = get_model(model_name, class_weight)

            if model_name == "GRADIENT_BOOSTING":

                # Apply class weights through sample_weight
                if weight_name == "NORMAL":
                    sample_weights = np.ones(len(y_train))

                elif weight_name == "BALANCED":
                    counts = y_train.value_counts()
                    sample_weights = y_train.map({
                        0: len(y_train) / (2 * counts[0]),
                        1: len(y_train) / (2 * counts[1])
                    }).to_numpy()

                else:
                    ai_weight = float(weight_name.split("_")[1])
                    sample_weights = y_train.map({
                        0: 1.0,
                        1: ai_weight
                    }).to_numpy()

                model.fit(
                    X_train,
                    y_train,
                    sample_weight=sample_weights
                )

            else:
                model.fit(X_train, y_train)

            predictions = model.predict(X_val)

            fold_f1.append(
                f1_score(y_val, predictions, zero_division=0)
            )

            fold_precision.append(
                precision_score(y_val, predictions, zero_division=0)
            )

            fold_recall.append(
                recall_score(y_val, predictions, zero_division=0)
            )

            fold_balanced_accuracy.append(
                balanced_accuracy_score(y_val, predictions)
            )

        result = {
            "model": model_name,
            "weight": weight_name,
            "mean_f1": np.mean(fold_f1),
            "mean_precision": np.mean(fold_precision),
            "mean_recall": np.mean(fold_recall),
            "mean_balanced_accuracy": np.mean(fold_balanced_accuracy)
        }

        results.append(result)

        print(
            f"{model_name:22} | {weight_name:10} | "
            f"F1: {result['mean_f1']:.4f} | "
            f"Precision: {result['mean_precision']:.4f} | "
            f"Recall: {result['mean_recall']:.4f}"
        )

# =====================================================
# 5. SAVE RESULTS
# =====================================================

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    by="mean_f1",
    ascending=False
)

output_path = "ML/data/processed/class_imbalance_results.csv"

results_df.to_csv(output_path, index=False)

print("\nFINAL RANKING")
print("=" * 65)
print(results_df.to_string(index=False))

print("\nResults saved to:", output_path)
print("\nCLASS IMBALANCE EXPERIMENT COMPLETED!")
