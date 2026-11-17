
import pandas as pd

# Results obtained from individual model evaluations
results = [
    {
        "Model": "Random Forest",
        "Accuracy": 0.7381443298969073,
        "AI Precision": 0.44036697247706424,
        "AI Recall": 0.42105263157894735,
        "AI F1-Score": 0.4304932735426009,
        "TN": 310,
        "FP": 61,
        "FN": 66,
        "TP": 48
    },
    {
        "Model": "Gradient Boosting",
        "Accuracy": 0.7752577319587629,
        "AI Precision": 0.5925925925925926,
        "AI Recall": 0.14035087719298245,
        "AI F1-Score": 0.22695035460992907,
        "TN": 360,
        "FP": 11,
        "FN": 98,
        "TP": 16
    },
    {
        "Model": "Logistic Regression",
        "Accuracy": 0.6412371134020619,
        "AI Precision": 0.3706896551724138,
        "AI Recall": 0.7543859649122807,
        "AI F1-Score": 0.49710982658959535,
        "TN": 225,
        "FP": 146,
        "FN": 28,
        "TP": 86
    }
]

# Create comparison DataFrame
df = pd.DataFrame(results)

# Display percentage metrics
percentage_columns = [
    "Accuracy",
    "AI Precision",
    "AI Recall",
    "AI F1-Score"
]

display_df = df.copy()

for column in percentage_columns:
    display_df[column] = (
        display_df[column] * 100
    ).round(2).astype(str) + "%"

print("\nMODEL COMPARISON RESULTS")
print("=" * 90)
print(display_df.to_string(index=False))

# Identify best model based on AI F1-score
best_model = df.loc[df["AI F1-Score"].idxmax()]

print("\nBEST MODEL BASED ON AI F1-SCORE")
print("-" * 40)
print("Model:", best_model["Model"])
print("AI F1-Score:", round(best_model["AI F1-Score"] * 100, 2), "%")

# Save comparison results
output_path = "ML/data/processed/model_comparison.csv"

df.to_csv(output_path, index=False)

print("\nComparison results saved to:", output_path)
