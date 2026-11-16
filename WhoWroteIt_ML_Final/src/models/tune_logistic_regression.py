
import pandas as pd

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold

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

# Pipeline: scaling + Logistic Regression
pipeline = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        max_iter=2000,
        random_state=42
    ))
])

# Parameters to test
param_grid = {
    "classifier__C": [0.01, 0.1, 1, 10, 100],
    "classifier__class_weight": [None, "balanced"]
}

# Group-based cross-validation
cv = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

grid_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="f1",
    cv=cv,
    n_jobs=-1,
    verbose=1
)

# Train and tune
grid_search.fit(X_train, y_train, groups=groups)

print("\nLOGISTIC REGRESSION TUNING RESULTS")
print("-" * 45)

print("Best Parameters:")
print(grid_search.best_params_)

print("\nBest Cross-Validation F1-Score:")
print(round(grid_search.best_score_, 4))

# Save best model
import joblib

joblib.dump(
    grid_search.best_estimator_,
    "ML/data/processed/best_logistic_regression.joblib"
)

print("\nBest model saved successfully!")
