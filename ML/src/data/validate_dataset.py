
import ast
import pandas as pd

DATASET_PATH = (
    "ML/data/raw/"
    "all_data_with_ada_embeddings_will_be_splitted_into_train_test_set.csv"
)


def validate_dataset():
    total_rows = 0
    label_counts = {}
    missing_codes = 0
    invalid_python = 0
    files_with_functions = 0
    total_functions = 0

    for chunk in pd.read_csv(
        DATASET_PATH,
        usecols=["code", "label"],
        chunksize=500,
    ):
        total_rows += len(chunk)

        for label, count in chunk["label"].value_counts().items():
            label_counts[label] = (
                label_counts.get(label, 0) + count
            )

        for code in chunk["code"]:
            if pd.isna(code) or not str(code).strip():
                missing_codes += 1
                continue

            try:
                tree = ast.parse(str(code))
            except (SyntaxError, ValueError, TypeError):
                invalid_python += 1
                continue

            functions = [
                node for node in tree.body
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                )
            ]

            if functions:
                files_with_functions += 1
                total_functions += len(functions)

    print("TOTAL RECORDS:", total_rows)
    print("LABEL COUNTS:", label_counts)
    print("MISSING OR EMPTY CODE:", missing_codes)
    print("INVALID PYTHON SAMPLES:", invalid_python)
    print("FILES WITH TOP-LEVEL FUNCTIONS:", files_with_functions)
    print("TOTAL TOP-LEVEL FUNCTIONS:", total_functions)


if __name__ == "__main__":
    validate_dataset()
