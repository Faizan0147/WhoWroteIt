"""
Step 6 - Evaluation.

    python -m src.evaluate_model

Scores both models with exactly the same metrics, each with its own saved
threshold (new 0.33, old 0.52), plus the default 0.50 for reference:

  new model -> new test set        (untouched until this step)
  new model -> new validation set  (checks the threshold holds on unseen data)
  old model -> old test set
  old model -> old test set without the 91 rows that also appear in old training
  old model -> new test set        (does the old model work on the new data?)
  new model -> old test set        (does the new model work on the old data?)

Writes  reports/evaluation_results.csv   all metrics for every row above
        reports/confusion_matrices.csv   TN / FP / FN / TP in matrix form
        reports/roc_pr_curves.png        ROC and precision-recall curves
"""

import warnings

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from src import config  # noqa: E402
from src.build_features import extract_features_frame, fill_missing  # noqa: E402


def compute_metrics(y_true, y_pred, y_prob):
    """All requested metrics. AI (label 1) is the positive class."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "samples": len(y_true),
        "human_samples": int((y_true == 0).sum()),
        "ai_samples": int((y_true == 1).sum()),
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
        "ai_precision": precision_score(y_true, y_pred, zero_division=0),
        "ai_recall": recall_score(y_true, y_pred, zero_division=0),
        "ai_f1": f1_score(y_true, y_pred, zero_division=0),
        "human_precision": precision_score(y_true, y_pred, pos_label=0,
                                           zero_division=0),
        "human_recall": recall_score(y_true, y_pred, pos_label=0,
                                     zero_division=0),
        "human_f1": f1_score(y_true, y_pred, pos_label=0, zero_division=0),
        "roc_auc": roc_auc_score(y_true, y_prob),
        "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
    }


def load_model(path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return joblib.load(path)


def load_new_split(split):
    data = pd.read_parquet(config.PROCESSED_DIR / f"{split}.parquet",
                           columns=["sample_id", "label", "code"])
    feats = pd.read_parquet(config.FEATURES_DIR / f"{split}_features.parquet")
    df = data.merge(feats, on="sample_id", validate="one_to_one")
    return df.rename(columns={"code": config.TEXT_COLUMN})


def load_old_test():
    df = pd.read_csv(config.OLD_TEST)[["function_code", "label"]]
    feats = extract_features_frame(df["function_code"], n_jobs=1)
    df = pd.concat([df.reset_index(drop=True), feats], axis=1)
    train_code = set(pd.read_csv(config.OLD_TRAIN)["function_code"])
    df["copy_in_old_train"] = df["function_code"].isin(train_code)
    return df


def ai_probability(bundle, df, batch=20000):
    X = fill_missing(df[config.NUMERIC_FEATURES],
                     bundle.get("numeric_medians") or {})
    X[config.TEXT_COLUMN] = df[config.TEXT_COLUMN].to_numpy()
    pipe = bundle["pipeline"]
    ai_col = list(pipe.named_steps["classifier"].classes_).index(1)
    out = np.empty(len(X))
    for i in range(0, len(X), batch):
        out[i:i + batch] = pipe.predict_proba(X.iloc[i:i + batch])[:, ai_col]
    return out


def main():
    new_model = load_model(config.NEW_MODEL_PATH)
    old_model = load_model(config.OLD_MODEL_PATH)
    new_test, new_val = load_new_split("test"), load_new_split("validation")
    old_test = load_old_test()
    for name, df in [("new test", new_test), ("new validation", new_val),
                     ("old test", old_test)]:
        bad = int(df[config.NUMERIC_FEATURES].isna().any(axis=1).sum())
        print(f"{name}: {len(df):,} samples, {bad} with missing features")

    runs = [  # (model name, bundle, test set name, data)
        ("new", new_model, "new test", new_test),
        ("new", new_model, "new validation", new_val),
        ("old", old_model, "old test", old_test),
        ("old", old_model, "new test", new_test),
        ("new", new_model, "old test", old_test),
    ]
    rows, matrices, curves = [], [], {}
    for model_name, bundle, test_name, df in runs:
        p = ai_probability(bundle, df)
        y = df["label"].to_numpy().astype(int)
        thr = float(bundle["threshold"])
        for rule, t in [("saved threshold", thr), ("default 0.50", 0.50)]:
            m = compute_metrics(y, (p >= t).astype(int), p)
            rows.append({"model": model_name, "test_set": test_name,
                         "threshold_rule": rule, "threshold": t, **m})
            if rule == "saved threshold":
                matrices.append({"model": model_name, "test_set": test_name,
                                 "threshold": t,
                                 "actual Human -> predicted Human (TN)": m["TN"],
                                 "actual Human -> predicted AI (FP)": m["FP"],
                                 "actual AI -> predicted Human (FN)": m["FN"],
                                 "actual AI -> predicted AI (TP)": m["TP"]})
        if test_name != "new validation":
            curves[f"{model_name} model on {test_name}"] = (y, p)
        if model_name == "old" and test_name == "old test":
            keep = ~df["copy_in_old_train"].to_numpy()
            m = compute_metrics(y[keep], (p[keep] >= thr).astype(int), p[keep])
            rows.append({"model": "old",
                         "test_set": "old test without train copies",
                         "threshold_rule": "saved threshold", "threshold": thr,
                         **m})
        print(f"done: {model_name} model on {test_name}", flush=True)

    results = pd.DataFrame(rows)
    results.to_csv(config.REPORTS_DIR / "evaluation_results.csv", index=False)
    pd.DataFrame(matrices).to_csv(config.REPORTS_DIR / "confusion_matrices.csv",
                                  index=False)

    # ---------------------------------------------------------- figure
    colors = {"old": "#2a78d6", "new": "#eb6834"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for label, (y, p) in curves.items():
        model_name = label.split()[0]
        own = label.endswith(f"on {model_name} test")
        style = dict(color=colors[model_name], lw=2, ls="-" if own else "--")
        fpr, tpr, _ = roc_curve(y, p)
        prec, rec, _ = precision_recall_curve(y, p)
        axes[0].plot(fpr, tpr, label=f"{label} (AUC {roc_auc_score(y, p):.3f})",
                     **style)
        axes[1].plot(rec, prec, label=label, **style)
    axes[0].plot([0, 1], [0, 1], color="#cccccc", lw=1)
    axes[0].set(title="ROC curves", xlabel="False positive rate",
                ylabel="True positive rate (AI recall)")
    axes[1].set(title="Precision-recall curves (AI class)", xlabel="AI recall",
                ylabel="AI precision", ylim=(0, 1.02))
    for ax in axes:
        ax.grid(color="#eeeeee")
    axes[0].legend(fontsize=7, frameon=False, loc="lower right")
    axes[1].legend(fontsize=7, frameon=False, loc="upper center",
                   bbox_to_anchor=(0.5, -0.16), ncol=2)
    fig.tight_layout()
    fig.savefig(config.REPORTS_DIR / "roc_pr_curves.png", dpi=150)

    show = ["model", "test_set", "threshold", "samples", "accuracy",
            "balanced_accuracy", "ai_precision", "ai_recall", "ai_f1",
            "roc_auc", "FP", "FN"]
    with pd.option_context("display.width", 220):
        print(results[results["threshold_rule"] == "saved threshold"][show]
              .round(4).to_string(index=False))


if __name__ == "__main__":
    main()
