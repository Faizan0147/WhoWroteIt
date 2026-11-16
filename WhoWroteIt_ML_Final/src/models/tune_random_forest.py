
import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import RandomizedSearchCV, StratifiedGroupKFold

# Load training data only
train_df = pd.read_csv("ML/data/processed/train.csv")

feature_columns = [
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

X_train = train_df[feature_columns]
y_train = train_df["label"]
groups = train_df["problem_id"]

# Base Random Forest model
model = RandomForestClassifier(random_state=42)

# Parameters to test
param_distributions = {
    "n_estimators": [100, 200, 300, 400],
    "max_depth": [None, 10, 20, 30],
    "min_samples_split": [2, 5, 10],
    "min_samples_leaf": [1, 2, 4],
    "class_weight": [None, "balanced", "balanced_subsample"]
}

# Group-based cross-validation
cv = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

# Randomized search
random_search = RandomizedSearchCV(
    estimator=model,
    param_distributions=param_distributions,
    n_iter=30,
    scoring="f1",
    cv=cv,
    n_jobs=-1,
    random_state=42,
    verbose=1
)

# Train and tune
random_search.fit(
    X_train,
    y_train,
    groups=groups
)

print("\nRANDOM FOREST TUNING RESULTS")
print("-" * 45)

print("Best Parameters:")
print(random_search.best_params_)

print("\nBest Cross-Validation F1-Score:")
print(round(random_search.best_score_, 4))

# Save best model
joblib.dump(
    random_search.best_estimator_,
    "ML/data/processed/best_random_forest.joblib"
)

print("\nBest Random Forest model saved successfully!")
