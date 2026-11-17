
from pathlib import Path
import pandas as pd

# Project root
ROOT = Path(__file__).resolve().parents[3]

# Input and output files
INPUT_FILE = ROOT / "ML" / "data" / "processed" / "train.csv"
OUTPUT_FILE = ROOT / "ML" / "data" / "processed" / "train_deduplicated_exact_code.csv"
REPORT_FILE = ROOT / "ML" / "data" / "processed" / "duplicate_removal_report.csv"

# Load original dataset
df = pd.read_csv(INPUT_FILE)

print("\nEXACT CODE DUPLICATE REMOVAL")
print("=" * 60)

print("Original rows:", len(df))

# Check required column
if "function_code" not in df.columns:
    raise ValueError("function_code column not found!")

# Count duplicate rows (excluding the first occurrence)
duplicate_mask = df.duplicated(subset=["function_code"], keep="first")

duplicate_rows = df[duplicate_mask].copy()

# Keep the first occurrence of each exact function_code
clean_df = df.drop_duplicates(
    subset=["function_code"],
    keep="first"
).copy()

# Save deduplicated dataset
clean_df.to_csv(OUTPUT_FILE, index=False)

# Create duplicate report
if not duplicate_rows.empty:
    report = (
        df.groupby("function_code", dropna=False)
        .agg(
            occurrences=("function_code", "size"),
            labels=("label", lambda x: ", ".join(map(str, sorted(x.unique())))),
            problem_ids=("problem_id", "nunique")
        )
        .reset_index()
    )

    report = report[report["occurrences"] > 1]
else:
    report = pd.DataFrame(
        columns=["function_code", "occurrences", "labels", "problem_ids"]
    )

report.to_csv(REPORT_FILE, index=False)

print("Duplicate rows removed:", len(df) - len(clean_df))
print("Remaining rows:", len(clean_df))
print("Original dataset preserved:", INPUT_FILE.exists())
print("\nSaved files:")
print(OUTPUT_FILE)
print(REPORT_FILE)

print("\nOriginal label distribution:")
print(df["label"].value_counts().sort_index())

print("\nDeduplicated label distribution:")
print(clean_df["label"].value_counts().sort_index())

print("\nDONE!")
