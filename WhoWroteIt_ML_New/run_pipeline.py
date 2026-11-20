"""
Run the whole project, from the raw dataset to the final comparison.

    python run_pipeline.py                      # everything (about 35 minutes)
    python run_pipeline.py --from train_model   # start at a later step

Each step saves its output, so you can also run any single step on its own,
for example:  python -m src.train_model
"""

import argparse
import subprocess
import sys
import time

STEPS = [
    "clean_dataset",       # 1. remove unusable samples (uses generate_labels)
    "deduplicate",         # 2. remove exact duplicate code
    "split_dataset",       # 3. grouped train / validation / test split
    "build_features",      # 4. the 21 numerical features
    "train_model",         # 5. TF-IDF + Logistic Regression, choose threshold
    "evaluate_model",      # 6. score old and new models
    "compare_old_vs_new",  # 7. old vs new table
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", default=STEPS[0], choices=STEPS)
    args = parser.parse_args()
    for step in STEPS[STEPS.index(args.start):]:
        print(f"\n=== {step} ===", flush=True)
        start = time.time()
        subprocess.run([sys.executable, "-m", f"src.{step}"], check=True)
        print(f"=== {step} finished in {time.time() - start:.0f}s ===",
              flush=True)
    print("\n=== tests ===", flush=True)
    subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], check=True)


if __name__ == "__main__":
    main()
