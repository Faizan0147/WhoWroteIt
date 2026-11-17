
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier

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

# Create Gradient Boosting model
model = GradientBoostingClassifier(
    n_estimators=100,
    learning_rate=0.1,
    max_depth=3,
    random_state=42
)

# Train the model
model.fit(X_train, y_train)

print("Gradient Boosting training completed!")
print("Training samples:", len(X_train))
print("Number of features:", len(feature_columns))
