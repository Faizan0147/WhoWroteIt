"""
Step 4 - The 21 numerical features.

    python -m src.build_features

extract_numeric_features(code) measures the 21 style features of one piece
of code (definitions in src/style_features.py). This file also computes them
once for every sample of every split and saves them, so training and
evaluation do not have to measure 1 million samples again.

Reads   data/processed/{train,validation,test}.parquet
Writes  data/processed/features/{train,validation,test}_features.parquet
"""

import time
import warnings
from multiprocessing import Pool

import numpy as np
import pandas as pd

from src import config
from src.style_features import (
    calculate_basic_features,
    calculate_lexical_features,
    extract_advanced_features,
)


def extract_numeric_features(code):
    """The 21 features of one code string. Raises ValueError for invalid Python."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        merged = {**calculate_basic_features(code),
                  **calculate_lexical_features(code),
                  **extract_advanced_features(code)}
    return {name: merged[name] for name in config.NUMERIC_FEATURES}


def _safe_extract(code):
    try:
        return extract_numeric_features(code)
    except (ValueError, SyntaxError, RecursionError, MemoryError):
        return {name: np.nan for name in config.NUMERIC_FEATURES}


def extract_features_frame(codes, n_jobs=2):
    """Features for many code strings -> DataFrame (one row per string)."""
    codes = list(codes)
    if n_jobs > 1 and len(codes) > 2000:
        with Pool(n_jobs) as pool:
            rows = pool.map(_safe_extract, codes, chunksize=200)
    else:
        rows = [_safe_extract(c) for c in codes]
    return pd.DataFrame(rows, columns=config.NUMERIC_FEATURES)


def fit_medians(df):
    """Median of each feature on the training data (used to fill gaps)."""
    medians = {}
    for column in config.NUMERIC_FEATURES:
        values = pd.to_numeric(df[column], errors="coerce").replace(
            [np.inf, -np.inf], np.nan)
        median = values.median()
        medians[column] = 0.0 if pd.isna(median) else float(median)
    return medians


def fill_missing(df, medians):
    """Replace missing / infinite feature values by the training medians."""
    df = df.copy()
    for column in config.NUMERIC_FEATURES:
        df[column] = pd.to_numeric(df[column], errors="coerce").replace(
            [np.inf, -np.inf], np.nan).fillna(medians.get(column, 0.0))
    return df


def main():
    config.FEATURES_DIR.mkdir(parents=True, exist_ok=True)
    for split in config.SPLITS:
        start = time.time()
        df = pd.read_parquet(config.PROCESSED_DIR / f"{split}.parquet",
                             columns=["sample_id", "code"])
        feats = extract_features_frame(df["code"])
        feats.insert(0, "sample_id", df["sample_id"].to_numpy())
        feats[config.NUMERIC_FEATURES] = feats[config.NUMERIC_FEATURES].astype(
            "float64")
        feats.to_parquet(config.FEATURES_DIR / f"{split}_features.parquet",
                         index=False, compression="zstd")
        n_bad = int(feats[config.NUMERIC_FEATURES].isna().any(axis=1).sum())
        print(f"{split}: {len(feats):,} samples, {n_bad} with missing "
              f"features ({time.time() - start:.0f}s)")


if __name__ == "__main__":
    main()
