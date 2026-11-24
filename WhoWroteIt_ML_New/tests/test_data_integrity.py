"""Checks that the splits are clean: no leaks, no duplicates, right labels."""

import pandas as pd
import pytest

from src import config


@pytest.fixture(scope="module")
def splits():
    cols = ["sample_id", "problem_id", "split_group", "label", "source",
            "code_sha1"]
    paths = {s: config.PROCESSED_DIR / f"{s}.parquet" for s in config.SPLITS}
    if not all(p.exists() for p in paths.values()):
        pytest.skip("data/processed/ is not in git: run run_pipeline.py first")
    return {s: pd.read_parquet(p, columns=cols) for s, p in paths.items()}


def test_no_problem_or_code_shared_between_splits(splits):
    for i, a in enumerate(config.SPLITS):
        for b in config.SPLITS[i + 1:]:
            for col in ["problem_id", "split_group", "code_sha1"]:
                assert not set(splits[a][col]) & set(splits[b][col]), (a, b, col)


def test_no_duplicates_and_correct_labels(splits):
    rows = pd.concat(splits.values())
    assert not rows["code_sha1"].duplicated().any()
    assert (rows.loc[rows["source"] == "human", "label"] == 0).all()
    assert (rows.loc[rows["source"] != "human", "label"] == 1).all()


def test_splits_hold_every_cleaned_sample(splits):
    report = pd.read_csv(config.REPORTS_DIR / "cleaning_report.csv")
    kept = report[(report["step"] == "deduplication") &
                  (report["source"] == "all") & (report["result"] == "kept")]
    assert sum(len(s) for s in splits.values()) == int(kept["count"].iloc[0])


def test_same_human_ai_mix_in_every_split(splits):
    shares = [s["label"].mean() for s in splits.values()]
    assert max(shares) - min(shares) < 0.01
