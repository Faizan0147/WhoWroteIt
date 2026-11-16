
import ast
import pandas as pd

from ML.src.features.basic_features import calculate_basic_features
from ML.src.features.lexical_features import calculate_lexical_features

DATASET_PATH = (
    "ML/data/raw/"
    "all_data_with_ada_embeddings_will_be_splitted_into_train_test_set.csv"
)

OUTPUT_PATH = "ML/data/processed/function_level_dataset.csv"


def extract_function_features(code):
    """Extract features from each top-level Python function."""
    tree = ast.parse(code)
    results = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_code = ast.get_source_segment(code, node)

            if not function_code:
                continue

            features = calculate_basic_features(function_code)
            features.update(calculate_lexical_features(function_code))

            features["function_name"] = node.name
            features["line_number"] = node.lineno
            features["function_code"] = function_code

            results.append(features)

    return results


def process_dataset():
    """Extract function-level features from the complete dataset."""
    total_records = 0
    invalid_records = 0
    empty_records = 0
    total_functions = 0

    # Write the output incrementally to avoid loading everything at once.
    first_chunk = True

    for chunk in pd.read_csv(
        DATASET_PATH,
        usecols=["submission_id", "code", "label"],
        chunksize=500,
    ):
        total_records += len(chunk)
        extracted_rows = []

        for _, row in chunk.iterrows():
            code = row["code"]

            if pd.isna(code) or not str(code).strip():
                empty_records += 1
                continue

            try:
                functions = extract_function_features(str(code))
            except (SyntaxError, ValueError, TypeError, RecursionError):
                invalid_records += 1
                continue

            for features in functions:
                # Preserve the original sample's identity and label.
                features["submission_id"] = row["submission_id"]
                features["label"] = int(row["label"])

                extracted_rows.append(features)

        if extracted_rows:
            output_df = pd.DataFrame(extracted_rows)

            output_df.to_csv(
                OUTPUT_PATH,
                mode="w" if first_chunk else "a",
                header=first_chunk,
                index=False,
            )

            first_chunk = False
            total_functions += len(output_df)

    if first_chunk:
        print("No functions were extracted. No output CSV was created.")
    else:
        print("\nFunction-level dataset created successfully!")

    print("Total input records:", total_records)
    print("Empty code records:", empty_records)
    print("Invalid code records:", invalid_records)
    print("Extracted functions:", total_functions)
    print("Output path:", OUTPUT_PATH)


if __name__ == "__main__":
    process_dataset()
