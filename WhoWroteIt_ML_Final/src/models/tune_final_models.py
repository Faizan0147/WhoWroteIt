
import pandas as pd
import numpy as np
import joblib

from pathlib import Path

from sklearn.model_selection import (
    StratifiedGroupKFold,
    RandomizedSearchCV
)

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier


# ==========================================================
# 1. LOAD TRAINING DATA
# ==========================================================

df = pd.read_csv("ML/data/processed/train.csv")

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

X = df[FEATURES]
y = df["label"]
groups = df["problem_id"]

if groups.isna().any():
    raise ValueError("Missing problem_id values found!")

print("TRAINING DATA:", X.shape)
print("HUMAN:", (y == 0).sum())
print("AI:", (y == 1).sum())


# ==========================================================
# 2. CROSS VALIDATION AND METRICS
# ==========================================================

cv = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

scoring = {
    "accuracy": "accuracy",
    "precision": "precision",
    "recall": "recall",
    "f1": "f1"
}


# ==========================================================
# 3. LOGISTIC REGRESSION
# ==========================================================

lr_pipeline = Pipeline([
    ("scaler", StandardScaler()),
    ("model", LogisticRegression(
        max_iter=5000,
        random_state=42
    ))
])

lr_params = {
    "model__C": [
        0.001, 0.01, 0.05, 0.1, 0.5,
        1, 2, 5, 10, 20, 50, 100
    ],
    "model__class_weight": [
        None,
        "balanced",
        {0: 1, 1: 1.5},
        {0: 1, 1: 2},
        {0: 1, 1: 3}
    ]
}

lr_search = RandomizedSearchCV(
    estimator=lr_pipeline,
    param_distributions=lr_params,
    n_iter=25,
    scoring=scoring,
    refit="f1",
    cv=cv,
    random_state=42,
    n_jobs=-1,
    verbose=1,
    return_train_score=False
)


# ==========================================================
# 4. RANDOM FOREST
# ==========================================================

rf_model = RandomForestClassifier(
    random_state=42,
    n_jobs=-1
)

rf_params = {
    "n_estimators": [300, 500, 700],
    "max_depth": [None, 8, 12, 16, 20],
    "min_samples_split": [2, 5, 10],
    "min_samples_leaf": [1, 2, 4],
    "max_features": ["sqrt", 0.7, None],
    "class_weight": [
        None,
        "balanced",
        "balanced_subsample",
        {0: 1, 1: 2},
        {0: 1, 1: 3}
    ]
}

rf_search = RandomizedSearchCV(
    estimator=rf_model,
    param_distributions=rf_params,
    n_iter=35,
    scoring=scoring,
    refit="f1",
    cv=cv,
    random_state=42,
    n_jobs=-1,
    verbose=1,
    return_train_score=False
)


# ==========================================================
# 5. RUN EXPERIMENTS
# ==========================================================

experiments = {
    "LOGISTIC_REGRESSION": lr_search,
    "RANDOM_FOREST": rf_search
}

all_results = []
best_models = {}

for model_name, search in experiments.items():

    print("\n" + "=" * 65)
    print("TUNING:", model_name)
    print("=" * 65)

    search.fit(X, y, groups=groups)

    best_index = search.best_index_
    results = search.cv_results_

    accuracy = results["mean_test_accuracy"][best_index]
    precision = results["mean_test_precision"][best_index]
    recall = results["mean_test_recall"][best_index]
    f1 = results["mean_test_f1"][best_index]

    print("\nBEST CROSS-VALIDATION RESULTS")
    print(f"Accuracy : {accuracy:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall   : {recall:.4f}")
    print(f"F1 Score : {f1:.4f}")

    print("\nBEST PARAMETERS:")
    print(search.best_params_)

    best_models[model_name] = search.best_estimator_

    result_df = pd.DataFrame(results)
    result_df["model"] = model_name
    all_results.append(result_df)


# ==========================================================
# 6. SAVE RESULTS AND MODELS
# ==========================================================

output_dir = Path("ML/data/processed")
output_dir.mkdir(parents=True, exist_ok=True)

models_dir = Path("ML/models")
models_dir.mkdir(parents=True, exist_ok=True)

combined_results = pd.concat(
    all_results,
    ignore_index=True
)

combined_results.to_csv(
    output_dir / "hyperparameter_tuning_results.csv",
    index=False
)

for name, model in best_models.items():
    filename = name.lower() + "_tuned.joblib"
    joblib.dump(model, models_dir / filename)


print("\n" + "=" * 65)
print("TUNING COMPLETED")
print("Results saved: ML/data/processed/hyperparameter_tuning_results.csv")
print("Models saved: ML/models/")
print("=" * 65)
