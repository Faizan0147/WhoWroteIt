
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Load training dataset
train_df = pd.read_csv("ML/data/processed/train.csv")

# Select numerical features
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

# Separate features and target
X_train = train_df[feature_columns]
y_train = train_df["label"]

# Create pipeline
model = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42
    ))
])

# Train model
model.fit(X_train, y_train)

print("Logistic Regression training completed!")
print("Training samples:", len(X_train))
print("Number of features:", len(feature_columns))
