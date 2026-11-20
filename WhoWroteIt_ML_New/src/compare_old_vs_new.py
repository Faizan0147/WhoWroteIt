"""
Step 7 - Old vs new comparison.

    python -m src.compare_old_vs_new

Both models use the same recipe (21 features + character TF-IDF + balanced
Logistic Regression + threshold chosen on training folds). Only the data
they learned from differs. This step puts their results side by side.

Two fairness rows are added:
  * "at old AI share": the new test set is 74 % AI, the old one 23.5 % AI.
    Precision, F1 and accuracy depend on that share, so the new model's
    rates (AI recall and false-positive rate) are re-applied to the old
    share. ROC-AUC, balanced accuracy and recalls do not depend on it.
  * "cross-dataset": each model scored on the OTHER dataset's test set.

Reads   reports/evaluation_results.csv, reports/split_report.csv,
        reports/training_summary.json, data/old/*.csv
Writes  reports/comparison_old_vs_new.csv
"""

import json

import pandas as pd

from src import config


def at_share(recall, fpr, share):
    """Accuracy, precision and F1 if the test set had this AI share."""
    tp, fp = recall * share, fpr * (1 - share)
    precision = tp / (tp + fp)
    accuracy = tp + (1 - fpr) * (1 - share)
    f1 = 2 * precision * recall / (precision + recall)
    return accuracy, precision, f1


def main():
    ev = pd.read_csv(config.REPORTS_DIR / "evaluation_results.csv")
    ev = ev[ev["threshold_rule"] == "saved threshold"].set_index(
        ["model", "test_set"])
    old, new = ev.loc[("old", "old test")], ev.loc[("new", "new test")]
    split = pd.read_csv(config.REPORTS_DIR / "split_report.csv")
    size = split[split["check"] == "samples"].set_index("split")["value"]
    summary = json.loads((config.REPORTS_DIR / "training_summary.json").read_text())
    old_train = pd.read_csv(config.OLD_TRAIN, usecols=["label"])

    new_total = int(size.sum())
    new_ai = int(split[split["check"] == "AI (label 1)"]["value"].sum())
    old_total = len(old_train) + int(old["samples"])
    old_ai = int((old_train["label"] == 1).sum() + old["ai_samples"])

    rows = [
        ("Total samples", old_total, new_total),
        ("Human samples", old_total - old_ai, new_total - new_ai),
        ("AI samples", old_ai, new_ai),
        ("AI share", round(old_ai / old_total, 4), round(new_ai / new_total, 4)),
        ("Training samples (model fitted on)", len(old_train),
         summary["training_rows"]),
        ("Validation samples", "none (cross-validation)", int(size["validation"])),
        ("Test samples", int(old["samples"]), int(new["samples"])),
        ("Selected threshold", old["threshold"], new["threshold"]),
    ]
    for key, label in [("accuracy", "Accuracy"),
                       ("balanced_accuracy", "Balanced accuracy"),
                       ("ai_precision", "AI precision"), ("ai_recall", "AI recall"),
                       ("ai_f1", "AI F1"), ("human_precision", "Human precision"),
                       ("human_recall", "Human recall"), ("human_f1", "Human F1"),
                       ("roc_auc", "ROC-AUC")]:
        rows.append((label, round(old[key], 4), round(new[key], 4)))
    for key in ["TN", "FP", "FN", "TP"]:
        rows.append((f"Confusion matrix {key}", int(old[key]), int(new[key])))
    rows.append(("False-positive rate (Human called AI)",
                 round(old["FP"] / (old["FP"] + old["TN"]), 4),
                 round(new["FP"] / (new["FP"] + new["TN"]), 4)))
    rows.append(("False-negative rate (AI missed)",
                 round(old["FN"] / (old["FN"] + old["TP"]), 4),
                 round(new["FN"] / (new["FN"] + new["TP"]), 4)))

    share = old["ai_samples"] / old["samples"]
    acc, prec, f1 = at_share(new["ai_recall"], 1 - new["human_recall"], share)
    rows += [
        (f"Accuracy at old AI share ({share:.1%})", round(old["accuracy"], 4),
         round(acc, 4)),
        (f"AI precision at old AI share ({share:.1%})",
         round(old["ai_precision"], 4), round(prec, 4)),
        (f"AI F1 at old AI share ({share:.1%})", round(old["ai_f1"], 4),
         round(f1, 4)),
    ]
    cross_old, cross_new = ev.loc[("old", "new test")], ev.loc[("new", "old test")]
    rows += [
        ("Cross-dataset ROC-AUC (model on the OTHER test set)",
         round(cross_old["roc_auc"], 4), round(cross_new["roc_auc"], 4)),
        ("Cross-dataset balanced accuracy",
         round(cross_old["balanced_accuracy"], 4),
         round(cross_new["balanced_accuracy"], 4)),
    ]
    clean_old = ev.loc[("old", "old test without train copies")]
    rows.append(("Old ROC-AUC without the 91 test rows copied in training",
                 round(clean_old["roc_auc"], 4), ""))

    table = pd.DataFrame(rows, columns=["metric", "old_model", "new_model"])
    table.to_csv(config.REPORTS_DIR / "comparison_old_vs_new.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 60):
        print(table.to_string(index=False))


if __name__ == "__main__":
    main()
