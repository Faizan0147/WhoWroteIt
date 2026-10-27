
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]

INPUT_FILE = (
    PROJECT_ROOT
    / "ML"
    / "data"
    / "processed"
    / "clean_function_dataset.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "ML" / "data" / "processed"

TRAIN_FILE = OUTPUT_DIR / "train.csv"
TEST_FILE = OUTPUT_DIR / "test.csv"
HOLDOUT_FILE = OUTPUT_DIR / "unrelated_holdout.csv"


def main():
    # Load the cleaned function-level dataset
    df = pd.read_csv(INPUT_FILE)

    # Keep records with known problem IDs for splitting
    known = df[df["problem_id"].notna()].copy()

    # Keep records with missing problem IDs separate
    holdout = df[df["problem_id"].isna()].copy()

    # Split by problem groups, not individual rows
    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.20,
        random_state=42,
    )

    train_indices, test_indices = next(
        splitter.split(
            known,
            y=known["label"],
            groups=known["problem_id"],
        )
    )

    train = known.iloc[train_indices].copy()
    test = known.iloc[test_indices].copy()

    # Check that no problem appears in both sets
    train_groups = set(train["problem_id"])
    test_groups = set(test["problem_id"])

    overlap = train_groups.intersection(test_groups)

    if overlap:
        raise ValueError(
            f"Data leakage: overlapping problem IDs: {overlap}"
        )

    # Save the three datasets
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    train.to_csv(TRAIN_FILE, index=False)
    test.to_csv(TEST_FILE, index=False)
    holdout.to_csv(HOLDOUT_FILE, index=False)

    # Display a summary
    print("Split completed successfully!")
    print("\nTraining rows:", len(train))
    print("Testing rows:", len(test))
    print("Holdout rows:", len(holdout))

    print("\nTraining problem groups:", train["problem_id"].nunique())
    print("Testing problem groups:", test["problem_id"].nunique())

    print("\nTraining label counts:")
    print(train["label"].value_counts().sort_index())

    print("\nTesting label counts:")
    print(test["label"].value_counts().sort_index())

    print("\nOverlapping problem IDs:", len(overlap))

    print("\nSaved files:")
    print(TRAIN_FILE)
    print(TEST_FILE)
    print(HOLDOUT_FILE)


if __name__ == "__main__":
    main()
