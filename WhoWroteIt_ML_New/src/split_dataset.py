"""
Step 3 - Grouped train / validation / test split.

    python -m src.split_dataset

All samples of one problem (the human version and its AI versions) must land
in the SAME split; otherwise the model could be tested on a problem it has
already seen. Problems whose description (docstring) is identical are grouped
together too, because their AI answers are almost the same.

How: StratifiedGroupKFold makes 20 equal folds with the same Human/AI mix;
14 folds -> train (70 %), 3 -> validation (15 %), 3 -> test (15 %).

Reads   data/interim/cleaned_samples.parquet, data/interim/problems.parquet
Writes  data/processed/{train,validation,test}.parquet
        reports/split_report.csv   size and class mix of each split, plus
                                   overlap checks (must be 0)
"""

import hashlib

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from src import config
from src.clean_dataset import PROBLEMS_PATH
from src.deduplicate import CLEANED_PATH


def docstring_key(doc):
    norm = " ".join(str(doc).strip().lower().split())
    return hashlib.sha1(norm.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def fold_to_split(fold):
    if fold < config.SPLIT_TRAIN_FOLDS:
        return "train"
    if fold < config.SPLIT_TRAIN_FOLDS + config.SPLIT_VAL_FOLDS:
        return "validation"
    return "test"


def main():
    meta = pd.read_parquet(CLEANED_PATH, columns=[
        "sample_id", "problem_id", "source", "label", "code_sha1", "norm_hash"])
    problems = pd.read_parquet(PROBLEMS_PATH)
    problems["split_group"] = problems["docstring"].map(docstring_key)
    meta = meta.merge(problems[["problem_id", "split_group"]], on="problem_id",
                      how="left", validate="many_to_one")

    splitter = StratifiedGroupKFold(n_splits=config.SPLIT_N_FOLDS, shuffle=True,
                                    random_state=config.RANDOM_STATE)
    fold = np.full(len(meta), -1)
    for k, (_, idx) in enumerate(splitter.split(meta, meta["label"],
                                                meta["split_group"])):
        fold[idx] = k
    meta["split"] = [fold_to_split(f) for f in fold]

    # ------------------------------------------------ report + leak checks
    rows = []
    for split in config.SPLITS:
        part = meta[meta["split"] == split]
        values = {
            "samples": len(part),
            "human (label 0)": int((part["label"] == 0).sum()),
            "AI (label 1)": int((part["label"] == 1).sum()),
            "AI share": round(float(part["label"].mean()), 4),
            "chatgpt": int((part["source"] == "chatgpt").sum()),
            "deepseek_coder": int((part["source"] == "deepseek_coder").sum()),
            "qwen": int((part["source"] == "qwen").sum()),
            "problems": part["problem_id"].nunique(),
        }
        rows += [{"check": k, "split": split, "value": v}
                 for k, v in values.items()]
    for i, a in enumerate(config.SPLITS):
        for b in config.SPLITS[i + 1:]:
            A, B = meta[meta["split"] == a], meta[meta["split"] == b]
            for col, name in [("problem_id", "overlap: same problem"),
                              ("split_group", "overlap: same docstring"),
                              ("code_sha1", "overlap: identical code"),
                              ("norm_hash", "overlap: near-identical code")]:
                rows.append({"check": name, "split": f"{a} vs {b}",
                             "value": len(set(A[col]) & set(B[col]))})
    report = pd.DataFrame(rows)
    for name in ["overlap: same problem", "overlap: same docstring",
                 "overlap: identical code"]:
        assert report.loc[report["check"] == name, "value"].sum() == 0, name
    report.to_csv(config.REPORTS_DIR / "split_report.csv", index=False)

    # ------------------------------------------------ write the splits
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    full = pd.read_parquet(CLEANED_PATH).merge(
        meta[["sample_id", "split_group", "split"]], on="sample_id",
        validate="one_to_one")
    for split in config.SPLITS:
        full[full["split"] == split].drop(columns=["split"]).to_parquet(
            config.PROCESSED_DIR / f"{split}.parquet", index=False,
            compression="zstd")
    print(report.to_string(index=False))


if __name__ == "__main__":
    main()
