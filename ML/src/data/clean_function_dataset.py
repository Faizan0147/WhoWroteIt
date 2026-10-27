
import pandas as pd

INPUT_PATH = (
    "ML/data/processed/"
    "function_level_dataset_with_features_and_problem_id.csv"
)

OUTPUT_PATH = (
    "ML/data/processed/"
    "clean_function_dataset.csv"
)


def clean_dataset():
    df = pd.read_csv(INPUT_PATH)

    original_count = len(df)

    # Identify exact function-code strings that have conflicting labels.
    labels_per_code = df.groupby("function_code")["label"].nunique()
    conflicting_codes = set(labels_per_code[labels_per_code > 1].index)

    # Exclude every record belonging to an ambiguous exact code string.
    ambiguous_mask = df["function_code"].isin(conflicting_codes)
    clean_df = df.loc[~ambiguous_mask].copy()

    # Preserve the original problem_id values, including missing IDs.
    clean_df.to_csv(OUTPUT_PATH, index=False)

    print("Dataset cleaning complete!")
    print("Original records:", original_count)
    print("Conflicting code strings:", len(conflicting_codes))
    print("Records excluded:", int(ambiguous_mask.sum()))
    print("Records remaining:", len(clean_df))
    print("Missing problem IDs:", int(clean_df["problem_id"].isna().sum()))
    print("\nLabel distribution:")
    print(clean_df["label"].value_counts().sort_index())
    print("\nSaved to:", OUTPUT_PATH)


if __name__ == "__main__":
    clean_dataset()
