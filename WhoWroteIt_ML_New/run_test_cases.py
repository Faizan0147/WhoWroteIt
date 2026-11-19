"""
Test the WhoWroteIt module with many different test cases.

    python run_test_cases.py                 # run all 7 test groups
    python run_test_cases.py --file my.py    # check your own code file
    python run_test_cases.py --code "def f(x):\n    return x"

Test groups
  1. Input handling     None, empty, whitespace, wrong type, broken syntax...
  2. Model settings     default model is "new" with threshold 0.33, old is 0.52
  3. Held-out test set  random real samples the model never saw, per source
  4. Unseen human code  functions from Python's own standard library,
                        written by CPython developers before AI coding tools
  5. Unseen AI code     functions written by Claude (an AI the model was
                        NOT trained on), in several styles
  6. Robustness         small harmless edits should not change the answer
  7. Consistency/speed  same input -> same answer; time per prediction

Writes  reports/test_case_results.csv   one row per test case
        reports/test_case_summary.csv   one row per group
"""

import argparse
import ast
import random
import sys
import sysconfig
import time
from pathlib import Path

import pandas as pd

from src import config
from src.predictor import DEFAULT_MODEL, load_model, predict_code

RESULTS = []


def record(group, case, code, expected_label=None, expect_invalid=False,
           model="new", note=""):
    """Run predict_code on one case and store whether it behaved as expected."""
    result = predict_code(code, model=model)
    if expect_invalid:
        passed = result["prediction"] == "Invalid input"
    else:
        passed = result["label"] == expected_label
    RESULTS.append({
        "group": group, "case": case, "model": model,
        "expected": ("Invalid input" if expect_invalid else
                     {0: "Human-written", 1: "AI-generated"}[expected_label]),
        "prediction": result["prediction"],
        "ai_probability": result["ai_probability"],
        "threshold": result["threshold"],
        "passed": passed, "note": note or (result["error"] or ""),
    })
    return result


# ------------------------------------------------------------------ group 1
def group_input_handling():
    cases = [
        ("None", None), ("empty string", ""), ("only spaces", "    "),
        ("only newlines and tabs", "\n\t\n"), ("a number, not text", 12345),
        ("a list, not text", ["def f(): pass"]),
        ("broken syntax", "def broken(:\n    pass"),
        ("Python 2 print", "print 'hello world'"),
        ("unclosed bracket", "x = [1, 2, 3"),
        ("bad indentation", "def f():\nreturn 1"),
        ("plain English text", "This is not code, just a sentence."),
    ]
    for name, code in cases:
        record("1. Input handling", name, code, expect_invalid=True)

    valid = [  # valid Python must NOT be rejected (label is not judged here)
        ("one line", "x = 1"),
        ("unicode identifiers", "def grüße(name):\n    return f'Hallo {name}'\n"),
        ("very long function (2,000 lines)",
         "def big():\n" + "".join(f"    v{i} = {i}\n" for i in range(2000))
         + "    return v1999\n"),
        ("Windows line endings", "def f(x):\r\n    return x + 1\r\n"),
        ("tabs for indentation", "def f(x):\n\treturn x * 2\n"),
    ]
    for name, code in valid:
        result = predict_code(code)
        RESULTS.append({
            "group": "1. Input handling", "case": name, "model": "new",
            "expected": "any valid prediction", "prediction": result["prediction"],
            "ai_probability": result["ai_probability"],
            "threshold": result["threshold"],
            "passed": result["label"] in (0, 1), "note": result["error"] or ""})


# ------------------------------------------------------------------ group 2
def group_model_settings():
    checks = [
        ("default model is 'new'", DEFAULT_MODEL == "new"),
        ("new model file is models/new_model.joblib",
         predict_code("x = 1")["model"] == "new"),
        ("new model threshold is 0.33",
         predict_code("x = 1")["threshold"] == 0.33
         and load_model("new")["threshold"] == 0.33),
        ("old model threshold is 0.52",
         predict_code("x = 1", model="old")["threshold"] == 0.52),
        ("label follows the threshold (prob >= 0.33 -> AI)", all(
            (r["ai_probability"] >= r["threshold"]) == (r["label"] == 1)
            for r in [predict_code(c) for c in
                      ["x = 1", "def f(a):\n    return a\n", "import os\n"]])),
        ("probabilities add up to 1", all(
            abs(r["ai_probability"] + r["human_probability"] - 1) < 1e-3
            for r in [predict_code("def f(a):\n    return a * 2\n")])),
    ]
    for name, ok in checks:
        RESULTS.append({"group": "2. Model settings", "case": name,
                        "model": "new", "expected": "true",
                        "prediction": str(ok), "ai_probability": None,
                        "threshold": None, "passed": bool(ok), "note": ""})


# ------------------------------------------------------------------ group 3
def group_held_out(per_source):
    test = pd.read_parquet(config.PROCESSED_DIR / "test.parquet",
                           columns=["sample_id", "source", "label", "code"])
    sample = test.groupby("source", group_keys=False).sample(
        per_source, random_state=123)
    for _, row in sample.iterrows():
        record("3. Held-out test samples", row["sample_id"], row["code"],
               expected_label=int(row["label"]), note=row["source"])


# ------------------------------------------------------------------ group 4
STDLIB_MODULES = ["textwrap", "shutil", "fnmatch", "glob", "heapq", "bisect",
                  "difflib", "statistics", "colorsys", "calendar", "csv",
                  "string", "posixpath", "tokenize", "pprint", "copy",
                  "base64", "html/__init__", "json/encoder", "urllib/parse"]


def stdlib_functions(limit_per_module=4):
    """Top-level functions (3-60 lines) from Python's standard library."""
    lib = Path(sysconfig.get_paths()["stdlib"])
    found = []
    for module in STDLIB_MODULES:
        path = lib / f"{module}.py"
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        taken = 0
        for node in ast.parse(source).body:
            if not isinstance(node, ast.FunctionDef) or node.decorator_list:
                continue
            segment = ast.get_source_segment(source, node)
            if segment and 3 <= segment.count("\n") + 1 <= 60:
                found.append((f"{module}.{node.name}", segment))
                taken += 1
                if taken == limit_per_module:
                    break
    return found


def group_unseen_human():
    for name, code in stdlib_functions():
        record("4. Unseen human code (Python stdlib)", name, code,
               expected_label=0)


# ------------------------------------------------------------------ group 5
# Written by Claude for this test, in several typical AI styles.
CLAUDE_CODE = {
    "type hints + docstring": '''def calculate_average(numbers: list[float]) -> float:
    """Calculate the average of a list of numbers.

    Args:
        numbers: A list of numeric values.

    Returns:
        The arithmetic mean of the numbers.

    Raises:
        ValueError: If the list is empty.
    """
    if not numbers:
        raise ValueError("The list of numbers cannot be empty.")
    return sum(numbers) / len(numbers)
''',
    "file reading with error handling": '''import json


def load_config(file_path):
    """Load a JSON configuration file and return its contents."""
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        print(f"Error: The file {file_path} was not found.")
        return {}
    except json.JSONDecodeError as e:
        print(f"Error: Failed to parse JSON - {e}")
        return {}
''',
    "palindrome check": '''def is_palindrome(text: str) -> bool:
    """Check whether a string is a palindrome, ignoring case and spaces."""
    # Normalize the string by removing spaces and converting to lowercase
    cleaned = "".join(char.lower() for char in text if char.isalnum())
    # Compare the string with its reverse
    return cleaned == cleaned[::-1]
''',
    "binary search": '''def binary_search(arr, target):
    """
    Perform binary search on a sorted list.

    :param arr: Sorted list of elements
    :param target: Element to search for
    :return: Index of the target if found, otherwise -1
    """
    left, right = 0, len(arr) - 1
    while left <= right:
        mid = (left + right) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1
''',
    "class with methods": '''class BankAccount:
    """A simple bank account with deposit and withdrawal operations."""

    def __init__(self, owner: str, balance: float = 0.0):
        self.owner = owner
        self.balance = balance

    def deposit(self, amount: float) -> None:
        """Deposit a positive amount into the account."""
        if amount <= 0:
            raise ValueError("Deposit amount must be positive.")
        self.balance += amount

    def withdraw(self, amount: float) -> None:
        """Withdraw an amount if sufficient funds are available."""
        if amount > self.balance:
            raise ValueError("Insufficient funds.")
        self.balance -= amount
''',
    "word frequency with Counter": '''from collections import Counter
import re


def count_words(text):
    """Return a dictionary mapping each word to its frequency."""
    words = re.findall(r"\\b\\w+\\b", text.lower())
    return dict(Counter(words))
''',
    "flatten nested list (recursive)": '''def flatten(nested_list):
    """Recursively flatten a nested list into a single list."""
    result = []
    for item in nested_list:
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result
''',
    "API request helper": '''import requests


def fetch_user_data(user_id: int, timeout: int = 10) -> dict:
    """Fetch user data from the API and return it as a dictionary."""
    url = f"https://api.example.com/users/{user_id}"
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.json()
''',
    "short, no docstring": '''def fizzbuzz(n):
    for i in range(1, n + 1):
        if i % 15 == 0:
            print("FizzBuzz")
        elif i % 3 == 0:
            print("Fizz")
        elif i % 5 == 0:
            print("Buzz")
        else:
            print(i)
''',
    "merge two sorted lists": '''def merge_sorted_lists(list1, list2):
    """Merge two sorted lists into a single sorted list."""
    merged = []
    i = j = 0
    while i < len(list1) and j < len(list2):
        if list1[i] <= list2[j]:
            merged.append(list1[i])
            i += 1
        else:
            merged.append(list2[j])
            j += 1
    # Append any remaining elements
    merged.extend(list1[i:])
    merged.extend(list2[j:])
    return merged
''',
    "dataclass": '''from dataclasses import dataclass


@dataclass
class Point:
    """Represents a point in 2D space."""

    x: float
    y: float

    def distance_to(self, other: "Point") -> float:
        """Calculate the Euclidean distance to another point."""
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5
''',
    "email validation": '''import re


def is_valid_email(email: str) -> bool:
    """Validate an email address using a regular expression."""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$"
    return re.match(pattern, email) is not None
''',
}


def group_unseen_ai():
    for name, code in CLAUDE_CODE.items():
        record("5. Unseen AI code (written by Claude)", name, code,
               expected_label=1)


# ------------------------------------------------------------------ group 6
EDITS = {
    "add a final newline": lambda c: c if c.endswith("\n") else c + "\n",
    "remove the final newline": lambda c: c.rstrip("\n"),
    "add a comment line at the top": lambda c: "# helper function\n" + c,
    "add a blank line at the end": lambda c: c + "\n\n",
}


def group_robustness(per_label):
    test = pd.read_parquet(config.PROCESSED_DIR / "test.parquet",
                           columns=["sample_id", "label", "code"])
    sample = test.groupby("label", group_keys=False).sample(
        per_label, random_state=321)
    for edit_name, edit in EDITS.items():
        flips = 0
        for code in sample["code"]:
            before = predict_code(code)["label"]
            after = predict_code(edit(code))["label"]
            flips += before != after
        rate = flips / len(sample)
        RESULTS.append({
            "group": "6. Robustness (decision kept after a harmless edit)",
            "case": edit_name, "model": "new",
            "expected": "decision kept", "prediction":
            f"{len(sample) - flips}/{len(sample)} kept",
            "ai_probability": None, "threshold": 0.33,
            "passed": rate <= 0.05, "note": f"{rate:.1%} of decisions changed"})


# ------------------------------------------------------------------ group 7
def group_consistency_speed():
    code = CLAUDE_CODE["binary search"]
    same = all(predict_code(code) == predict_code(code) for _ in range(5))
    RESULTS.append({"group": "7. Consistency and speed",
                    "case": "same input 5 times -> same answer", "model": "new",
                    "expected": "identical", "prediction": str(same),
                    "ai_probability": None, "threshold": 0.33, "passed": same,
                    "note": ""})
    snippets = list(CLAUDE_CODE.values()) * 10
    predict_code(snippets[0])                         # model already loaded
    start = time.perf_counter()
    for snippet in snippets:
        predict_code(snippet)
    ms = (time.perf_counter() - start) / len(snippets) * 1000
    RESULTS.append({"group": "7. Consistency and speed",
                    "case": f"average time per prediction ({len(snippets)} calls)",
                    "model": "new", "expected": "under 100 ms",
                    "prediction": f"{ms:.1f} ms", "ai_probability": None,
                    "threshold": 0.33, "passed": ms < 100, "note": ""})


# ------------------------------------------------------------------ report
def summarize():
    df = pd.DataFrame(RESULTS)
    config.REPORTS_DIR.mkdir(exist_ok=True)
    df.to_csv(config.REPORTS_DIR / "test_case_results.csv", index=False)
    summary = (df.groupby("group", sort=False)["passed"]
               .agg(cases="size", passed="sum").reset_index())
    summary["pass_rate"] = (summary["passed"] / summary["cases"]).round(4)
    summary.to_csv(config.REPORTS_DIR / "test_case_summary.csv", index=False)
    return df, summary


def check_one(code, label):
    for model in ["new", "old"]:
        r = predict_code(code, model=model)
        print(f"{label} | {model} model -> {r['prediction']}"
              + (f" (AI probability {r['ai_probability']}, threshold "
                 f"{r['threshold']})" if r["label"] is not None
                 else f" ({r['error']})"))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--file", help="check the code in this .py file")
    parser.add_argument("--code", help="check this code string")
    parser.add_argument("--per-source", type=int, default=250,
                        help="held-out samples per source (default 250)")
    args = parser.parse_args()

    if args.file:
        check_one(Path(args.file).read_text(encoding="utf-8"), args.file)
        return
    if args.code is not None:
        check_one(args.code.encode().decode("unicode_escape"), "your code")
        return

    random.seed(config.RANDOM_STATE)
    start = time.time()
    for name, step in [("input handling", group_input_handling),
                       ("model settings", group_model_settings),
                       ("held-out test samples",
                        lambda: group_held_out(args.per_source)),
                       ("unseen human code", group_unseen_human),
                       ("unseen AI code", group_unseen_ai),
                       ("robustness", lambda: group_robustness(100)),
                       ("consistency and speed", group_consistency_speed)]:
        step()
        print(f"done: {name}", flush=True)
    df, summary = summarize()
    print()
    print(summary.to_string(index=False))
    print(f"\n{int(df['passed'].sum())}/{len(df)} test cases passed "
          f"({time.time() - start:.0f}s). Details: reports/test_case_results.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
