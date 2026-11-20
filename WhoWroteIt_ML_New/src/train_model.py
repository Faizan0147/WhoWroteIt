"""
Step 5 - Train the Logistic Regression model and choose its threshold.

    python -m src.train_model

The model (same recipe as the old WhoWroteIt model):

    code ──► 21 style features ──► StandardScaler ─┐
         └─► character TF-IDF (2-5 character      ├─► LogisticRegression ──► AI probability
             patterns, top 60,000)                ┘   (balanced classes)

Both parts are fitted on training rows only.

Steps
  1. Take 15,000 problems (all their samples) from the training split.
  2. Pick the decision threshold with 5-fold grouped cross-validation
     (src/optimize_threshold.py).
  3. Train the final model on all those rows and save it with its threshold.

Writes  models/new_model.joblib
        reports/threshold_search.csv     scores at every threshold tried
        reports/training_summary.json    rows used, threshold, settings
"""

import json
import time

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src import config
from src.build_features import fill_missing, fit_medians
from src.optimize_threshold import (
    choose_threshold,
    out_of_fold_probabilities,
    threshold_table,
)


def make_model():
    """21 scaled features + character TF-IDF -> balanced Logistic Regression."""
    preprocessor = ColumnTransformer(transformers=[
        ("numeric", Pipeline(steps=[("scaler", StandardScaler())]),
         config.NUMERIC_FEATURES),
        ("text", TfidfVectorizer(**config.TFIDF_PARAMS), config.TEXT_COLUMN),
    ])
    return Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("classifier", LogisticRegression(**config.LOGREG_PARAMS)),
    ])


def load_split(split):
    """A split's code, labels and groups, joined with its 21 features."""
    data = pd.read_parquet(config.PROCESSED_DIR / f"{split}.parquet", columns=[
        "sample_id", "problem_id", "split_group", "source", "label", "code"])
    feats = pd.read_parquet(config.FEATURES_DIR / f"{split}_features.parquet")
    df = data.merge(feats, on="sample_id", how="left", validate="one_to_one")
    return df.rename(columns={"code": config.TEXT_COLUMN})


def sample_problems(train_df, max_problems):
    """Random whole docstring-groups until max_problems problems are taken."""
    groups = (train_df.groupby("split_group")["problem_id"].nunique()
              .sample(frac=1.0, random_state=config.RANDOM_STATE))
    keep = groups.index[groups.cumsum() <= max_problems]
    return train_df[train_df["split_group"].isin(set(keep))].copy()


def main():
    start = time.time()
    df = sample_problems(load_split("train"), config.TRAIN_MAX_PROBLEMS)
    df = df.sort_values("sample_id").reset_index(drop=True)
    medians = fit_medians(df)
    df = fill_missing(df, medians)

    X = df[config.NUMERIC_FEATURES + [config.TEXT_COLUMN]]
    y = df["label"].astype(int)
    groups = df["split_group"].astype(str)
    print(f"training rows: {len(df):,} "
          f"(human {int((y == 0).sum()):,}, AI {int((y == 1).sum()):,}), "
          f"problems: {df['problem_id'].nunique():,}", flush=True)

    # 1. threshold from out-of-fold predictions on the training rows
    oof = out_of_fold_probabilities(make_model, X, y, groups,
                                    config.THRESHOLD_FOLDS)
    threshold, oof_f1 = choose_threshold(y.to_numpy(), oof)
    table = threshold_table(y.to_numpy(), oof)
    table.to_csv(config.REPORTS_DIR / "threshold_search.csv", index=False)
    print(f"chosen threshold: {threshold} (AI F1 on training folds "
          f"{oof_f1:.4f})", flush=True)

    # 2. final model on all training rows
    model = make_model().fit(X, y)
    vectorizer = model.named_steps["preprocessor"].named_transformers_["text"]
    if hasattr(vectorizer, "stop_words_"):
        # millions of discarded patterns, kept only for inspection;
        # removing them does not change predictions and shrinks the file
        delattr(vectorizer, "stop_words_")

    bundle = {
        "pipeline": model,
        "threshold": threshold,
        "numeric_features": config.NUMERIC_FEATURES,
        "text_column": config.TEXT_COLUMN,
        "numeric_medians": medians,
        "label_mapping": {0: "Human", 1: "AI"},
        "training_rows": int(len(df)),
        "training_problems": int(df["problem_id"].nunique()),
    }
    config.NEW_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, config.NEW_MODEL_PATH, compress=3)

    summary = {
        "training_rows": int(len(df)),
        "training_human": int((y == 0).sum()),
        "training_ai": int((y == 1).sum()),
        "training_problems": int(df["problem_id"].nunique()),
        "threshold": threshold,
        "ai_f1_at_threshold_training_folds": round(float(oof_f1), 4),
        "tfidf": {k: list(v) if isinstance(v, tuple) else v
                  for k, v in config.TFIDF_PARAMS.items()},
        "logistic_regression": config.LOGREG_PARAMS,
        "minutes": round((time.time() - start) / 60, 1),
    }
    with open(config.REPORTS_DIR / "training_summary.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print(f"saved {config.NEW_MODEL_PATH} "
          f"({config.NEW_MODEL_PATH.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
