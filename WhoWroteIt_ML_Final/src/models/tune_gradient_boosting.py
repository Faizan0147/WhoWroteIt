
import pandas as pd
import joblib

from sklearn.ensemble import GradientBoostingClassifier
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

# Base model
model = GradientBoostingClassifier(random_state=42)

# Parameters to test
param_distributions = {
    "n_estimators": [50, 100, 150, 200, 300],
    "learning_rate": [0.01, 0.05, 0.1, 0.2],
    "max_depth": [2, 3, 4, 5],
    "min_samples_split": [2, 5, 10],
    "min_samples_leaf": [1, 2, 4],
    "subsample": [0.7, 0.8, 0.9, 1.0]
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

print("\nGRADIENT BOOSTING TUNING RESULTS")
print("-" * 45)

print("Best Parameters:")
print(random_search.best_params_)

print("\nBest Cross-Validation F1-Score:")
print(round(random_search.best_score_, 4))

# Save best model
joblib.dump(
    random_search.best_estimator_,
    "ML/data/processed/best_gradient_boosting.joblib"
)

print("\nBest Gradient Boosting model saved successfully!")
