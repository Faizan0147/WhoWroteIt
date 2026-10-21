
import ast
import pandas as pd
from ML.src.features.basic_features import calculate_basic_features


def extract_function_features(code):
    tree = ast.parse(code)
    results = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_code = ast.get_source_segment(code, node)

            features = calculate_basic_features(function_code)

            features["function_name"] = node.name
            features["line_number"] = node.lineno

            results.append(features)

    return results


if __name__ == "__main__":
    sample_code = """
def add(a, b):
    return a + b

def is_even(number):
    return number % 2 == 0

def greet(name):
    message = "Hello " + name
    return message
"""

    functions = extract_function_features(sample_code)

    # Convert extracted features into a Pandas DataFrame
    df = pd.DataFrame(functions)

    print("\nExtracted Features DataFrame:\n")
    print(df)

    print("\nDataFrame Information:\n")
    print(df.info())

    # Save the DataFrame as a CSV file
    df.to_csv(
        "ML/data/processed/sample_function_features.csv",
        index=False
    )

    print("\nDataFrame saved successfully!")
