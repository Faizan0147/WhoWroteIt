"""
Step 2 - Duplicate removal (done BEFORE splitting, so no copy can leak
from the training set into the test set).

    python -m src.deduplicate

Rules
  * Two samples are duplicates when their code text is exactly the same.
  * If the same code appears as both Human and AI, nobody can say which label
    is right, so every copy is removed ("conflicting label").
  * Otherwise the first copy (in file order) is kept and the rest removed.

Also stores a "whitespace-normalised" fingerprint of each sample, used by the
split step to report near-duplicates (nothing is removed because of it).

Reads   data/interim/valid_samples.parquet
Writes  data/interim/cleaned_samples.parquet   (temporary file)
        adds the duplicate counts to reports/cleaning_report.csv
"""

import hashlib

import numpy as np
import pandas as pd

from src import config
from src.clean_dataset import REPORT_PATH, VALID_SAMPLES_PATH

CLEANED_PATH = config.INTERIM_DIR / "cleaned_samples.parquet"
SOURCE_ORDER = {s: i for i, (s, _) in enumerate(config.CODE_FIELDS.values())}


def normalized_hash(code):
    """Fingerprint that ignores trailing spaces and blank first/last lines."""
    lines = [line.rstrip() for line in code.splitlines()]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return hashlib.sha1("\n".join(lines).encode("utf-8", "surrogatepass")
                        ).hexdigest()[:20]


def main():
    df = pd.read_parquet(VALID_SAMPLES_PATH)
    order = df["raw_line"].astype(np.int64) * 10 + df["source"].map(SOURCE_ORDER)
    df = df.assign(_order=order).sort_values("_order").reset_index(drop=True)

    groups = df.groupby("code_sha1", sort=False)
    copies = groups["sample_id"].transform("size")
    n_labels = groups["label"].transform("nunique")
    n_problems = groups["problem_id"].transform("nunique")
    rank = groups.cumcount()

    is_dup = copies > 1
    conflict = is_dup & (n_labels > 1)
    later_copy = is_dup & ~conflict & (rank > 0)

    action = pd.Series("kept", index=df.index)
    action[conflict] = "removed: conflicting label (same code as Human and AI)"
    action[later_copy & (n_problems == 1)] = "removed: duplicate in the same problem"
    action[later_copy & (n_problems > 1)] = "removed: duplicate in another problem"

    rows = []
    for (source, act), n in pd.crosstab(df["source"], action).stack().items():
        if n:
            rows.append({"step": "deduplication", "source": source,
                         "result": act, "count": int(n)})
    rows.append({"step": "deduplication", "source": "all",
                 "result": "exact-duplicate groups found",
                 "count": int(df.loc[is_dup, "code_sha1"].nunique())})

    keep = df[action == "kept"].copy()
    rows.append({"step": "deduplication", "source": "all", "result": "kept",
                 "count": len(keep)})
    assert not keep["code_sha1"].duplicated().any()

    keep["norm_hash"] = [normalized_hash(c) for c in keep["code"]]
    cols = ["sample_id", "problem_id", "source", "source_field", "label",
            "raw_line", "code_length", "code_sha1", "norm_hash", "code"]
    keep[cols].reset_index(drop=True).to_parquet(CLEANED_PATH, index=False,
                                                 compression="zstd")

    report = pd.read_csv(REPORT_PATH)
    report = report[report["step"] != "deduplication"]       # safe to re-run
    report = pd.concat([report, pd.DataFrame(rows)], ignore_index=True)
    report.to_csv(REPORT_PATH, index=False)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
