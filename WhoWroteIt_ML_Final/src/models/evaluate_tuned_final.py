
import pandas as pd
import joblib

from pathlib import Path
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report
)

# Load test data
df = pd.read_csv("ML/data/processed/test.csv")

features = [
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

X_test = df[features]
y_test = df["label"]

models = {
    "LOGISTIC_REGRESSION": "ML/models/logistic_regression_tuned.joblib",
    "RANDOM_FOREST": "ML/models/random_forest_tuned.joblib"
}

results = []

for name, path in models.items():

    model = joblib.load(path)
    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)
    precision = precision_score(
        y_test, predictions, zero_division=0
    )
    recall = recall_score(
        y_test, predictions, zero_division=0
    )
    f1 = f1_score(
        y_test, predictions, zero_division=0
    )

    cm = confusion_matrix(y_test, predictions)

    print("\n" + "=" * 60)
    print(name)
    print("=" * 60)

    print(f"Accuracy : {accuracy:.4f}")
    print(f"AI Precision: {precision:.4f}")
    print(f"AI Recall   : {recall:.4f}")
    print(f"AI F1       : {f1:.4f}")

    print("\nConfusion Matrix:")
    print(cm)

    print("\nClassification Report:")
    print(classification_report(
        y_test,
        predictions,
        target_names=["Human", "AI"],
        zero_division=0
    ))

    results.append({
        "model": name,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1
    })

result_df = pd.DataFrame(results)

Path("ML/data/processed").mkdir(
    parents=True, exist_ok=True
)

result_df.to_csv(
    "ML/data/processed/final_tuned_test_results.csv",
    index=False
)

print("\nFINAL MODEL COMPARISON")
print(result_df.to_string(index=False))

print("\nResults saved successfully.")
