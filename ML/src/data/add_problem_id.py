
import pandas as pd

RAW_PATH = (
    "ML/data/raw/"
    "all_data_with_ada_embeddings_will_be_splitted_into_train_test_set.csv"
)
FUNCTION_PATH = "ML/data/processed/function_level_dataset_with_features_and_problem_id.csv"

OUTPUT_PATH = "ML/data/processed/clean_function_dataset.csv"


def add_problem_id():
    print("Reading original dataset...")

    # Sirf required columns read karo.
    original = pd.read_csv(
        RAW_PATH,
        usecols=["submission_id", "problem_id", "code", "label"],
    )

    functions = pd.read_csv(FUNCTION_PATH)

    # Original records mein submission metadata aur code match karo.
    original["code"] = original["code"].fillna("").astype(str)
    functions["function_code"] = (
        functions["function_code"].fillna("").astype(str)
    )

    original["label"] = original["label"].astype(int)
    functions["label"] = functions["label"].astype(int)

    # Har extracted function ko uske original submission se match karo.
    matched = functions.merge(
        original,
        left_on=["submission_id", "label"],
        right_on=["submission_id", "label"],
        how="left",
        suffixes=("", "_original"),
    )

    # Exact function text original submission ke code mein hona chahiye.
    matched["code_match"] = matched.apply(
        lambda row: (
            row["function_code"] in row["code"]
            if pd.notna(row["code"])
            else False
        ),
        axis=1,
    )

    # Sirf exact code matches ko use karo.
    matched = matched[matched["code_match"]].copy()

    # Har function ko problem_id assign karne ke liye unique mapping check karo.
    mapping = (
        matched[["submission_id", "function_name", "line_number", "problem_id"]]
        .drop_duplicates()
    )

    key = ["submission_id", "function_name", "line_number"]
    counts = mapping.groupby(key)["problem_id"].nunique()
    ambiguous_keys = counts[counts > 1].index

    if len(ambiguous_keys):
        print(
            "Warning: some function keys map to multiple problem IDs:",
            len(ambiguous_keys),
        )

    mapping = mapping.drop_duplicates(subset=key, keep=False)

    result = functions.merge(
        mapping,
        on=key,
        how="left",
        validate="many_to_one",
    )

    result.to_csv(OUTPUT_PATH, index=False)

    print("\nMetadata matching complete.")
    print("Original function records:", len(functions))
    print("Records with problem_id:", int(result["problem_id"].notna().sum()))
    print("Records without problem_id:", int(result["problem_id"].isna().sum()))
    print("Output:", OUTPUT_PATH)


if __name__ == "__main__":
    add_problem_id()

