# WhoWroteIt: is this Python code written by a human or by AI?

WhoWroteIt reads a piece of Python code and predicts whether a **human (0)**
or an **AI model (1)** wrote it. It uses one model: **Logistic Regression**
on 21 hand-made style features plus character TF-IDF.

This folder holds two trained models built with the same recipe:

* **new model**: trained on the new dataset (OSS-forge/HumanVsAICode,
  Python): human GitHub functions vs code written by ChatGPT, DeepSeek-Coder
  and Qwen. **This is the default model.**
* **old model**: the original WhoWroteIt model, kept unchanged for comparison.

## Quick start

```bash
pip install -r requirements.txt
```

```python
from src.predictor import predict_code

predict_code("def add(a, b):\n    return a + b\n")
# {'prediction': 'AI-generated' or 'Human-written', 'label': 1 or 0,
#  'ai_probability': ..., 'human_probability': ..., 'threshold': 0.33,
#  'model': 'new', 'error': None}

predict_code(code, model="old")      # use the old model instead (threshold 0.52)
```

Run the tests: `python -m pytest -q tests`

Rebuild everything from the raw dataset (about 35 minutes on 2 CPUs):
`python run_pipeline.py`

## Results

Both models on their own untouched test sets, from `python run_pipeline.py`:

| Metric | Old model | New model |
|---|---:|---:|
| Test samples | 485 | 164,007 |
| Selected threshold | 0.52 | 0.33 |
| Accuracy | 0.7732 | 0.9418 |
| Balanced accuracy | 0.7272 | 0.9185 |
| AI precision | 0.5141 | 0.9556 |
| AI recall | 0.6404 | 0.9665 |
| AI F1 | 0.5703 | 0.9610 |
| Human precision | 0.8805 | 0.9000 |
| Human recall | 0.8140 | 0.8705 |
| Human F1 | 0.8459 | 0.8850 |
| ROC-AUC | 0.7951 | 0.9818 |
| Confusion matrix (TN / FP / FN / TP) | 302 / 69 / 41 / 73 | 36,754 / 5,469 / 4,082 / 117,702 |

The new model is better on every metric, including after adjusting for the
different Human/AI mix of the two test sets. Neither model works on the
other dataset's code. Read `reports/final_recommendation.md` before using
the model.

## Testing with different test cases

```bash
python run_test_cases.py                    # 1,110 test cases in 7 groups (about 20 s)
python run_test_cases.py --file my_code.py  # check your own file (new and old model)
python run_test_cases.py --code "def add(a, b):\n    return a + b"
```

Results are written to `reports/test_case_results.csv` (one row per case)
and `reports/test_case_summary.csv` (one row per group). Last run:

| Group | Passed |
|---|---:|
| 1. Input handling (None, empty, wrong type, broken syntax, unusual valid code) | 16 / 16 |
| 2. Model settings (default new model, thresholds 0.33 / 0.52) | 6 / 6 |
| 3. Held-out test samples, 250 per source | 947 / 1,000 |
| 4. Unseen human code (Python standard library) | 21 / 70 |
| 5. Unseen AI code (written by Claude, not in training) | 12 / 12 |
| 6. Robustness: decision kept after a harmless edit (≤ 5 % changed) | 2 / 4 |
| 7. Consistency and speed (5.7 ms per prediction) | 2 / 2 |

Group 4 shows the model's main weakness: it calls human code that has a
docstring "AI". The human code it learned from had its docstrings removed,
so it treats a docstring as an AI sign. Without their docstrings, 36 of the
51 standard-library functions that had one are called human; with them, only 7.
Adding blank lines at the end of a file also changed 24 % of decisions.

## Folder structure

```
WhoWroteIt_ML/
├── README.md                 this file
├── requirements.txt          the Python libraries (exact versions)
├── run_pipeline.py           runs steps 1-7 below, then the tests
├── run_test_cases.py         1,110 test cases, or check your own code
├── .gitignore                files git should not upload
│
├── data/
│   ├── raw/python_dataset.zip     the new dataset, exactly as downloaded
│   ├── old/train_deduplicated_exact_code.csv   old dataset: training part
│   ├── old/test.csv                            old dataset: test part
│   ├── CHECKSUMS.sha256           fingerprints proving the originals are unchanged
│   └── processed/                 made by the pipeline
│       ├── train.parquet  validation.parquet  test.parquet
│       └── features/train_features.parquet  validation_…  test_…
│
├── models/
│   ├── new_model.joblib      the new model (default)
│   └── old_model.joblib      the original old model, unchanged
│
├── src/                      the code, one file per step
│   ├── config.py             all settings and folder paths
│   ├── generate_labels.py    human = 0, AI = 1
│   ├── clean_dataset.py      step 1: remove unusable code
│   ├── deduplicate.py        step 2: remove duplicate code
│   ├── split_dataset.py      step 3: grouped train/validation/test split
│   ├── style_features.py     the 21 feature definitions (from the old project)
│   ├── build_features.py     step 4: compute the 21 features
│   ├── optimize_threshold.py how the decision threshold is chosen
│   ├── train_model.py        step 5: TF-IDF + Logistic Regression training
│   ├── evaluate_model.py     step 6: test both models
│   ├── compare_old_vs_new.py step 7: old vs new table
│   └── predictor.py          predict_code(), for using the model
│
├── reports/                  results written by the pipeline
│   ├── cleaning_report.csv        what was removed during cleaning and why
│   ├── split_report.csv           size of each split + leak checks
│   ├── threshold_search.csv       scores at every threshold tried
│   ├── training_summary.json      what the model was trained on
│   ├── evaluation_results.csv     all metrics for both models
│   ├── confusion_matrices.csv     right/wrong counts for both models
│   ├── roc_pr_curves.png          ROC and precision-recall curves
│   ├── comparison_old_vs_new.csv  the old vs new table
│   ├── test_case_results.csv      every test case and its result
│   ├── test_case_summary.csv      pass rate per test group
│   └── final_recommendation.md    which model to use, and the caveats
│
└── tests/
    ├── test_predictor.py     predict_code works, default model, thresholds
    ├── test_features.py      the 21 features match the old project
    └── test_data_integrity.py splits do not leak into each other
```

`data/interim/` appears while the pipeline runs. It holds temporary files
between steps 1 and 3, is rebuilt on every run, and is not needed afterwards.

## How it works, step by step

1. **Cleaning** (`clean_dataset.py`). Each of the 285,249 records has one
   human and three AI versions of the same function, giving 1,141,000
   samples. Samples that are empty or are not valid Python are removed:
   1,106,811 remain. The code text is never reformatted.
2. **Labels** (`generate_labels.py`). `human_code` → 0; `chatgpt_code`,
   `dsc_code` (DeepSeek-Coder 33B) and `qwen_code` → 1. Each sample keeps
   its problem id.
3. **Duplicate removal** (`deduplicate.py`). Exactly identical code is kept
   once. Code that appears as both human and AI is removed, because its true
   label is unknown. 1,093,384 samples remain.
4. **Grouped split** (`split_dataset.py`). 70 % train, 15 % validation,
   15 % test. All versions of one problem stay in the same split, so the
   model is never tested on a problem it has seen. The split report
   confirms 0 shared problems and 0 shared code between splits.
5. **21 features** (`style_features.py`, `build_features.py`). These are
   measurements of coding style: length, whitespace share, identifier
   length, number of functions, comments, blank lines, line lengths, naming
   style, returns, list comprehensions, 4-space indentation, trailing
   spaces, spacing around operators, docstrings. The definitions are copied
   unchanged from the old project.
6. **Character TF-IDF + Logistic Regression** (`train_model.py`). TF-IDF
   counts short runs of 2 to 5 characters (such as `def `, `self.`, `):`)
   and keeps the 60,000 most common in the training code. Together with the
   21 scaled features, this gives 60,021 numbers per sample. A balanced
   Logistic Regression (C=1) learns one weight for each number.
7. **Threshold** (`optimize_threshold.py`). The model gives a probability
   between 0 and 1. Each training row gets a probability from a model that
   did not see it (5-fold cross-validation), and every cut-off from 0.10 to
   0.90 is tried. The one with the best AI F1 is kept: **0.33**.
8. **Evaluation and comparison** (`evaluate_model.py`,
   `compare_old_vs_new.py`). Both models are scored on their own test sets
   with the same metrics, and on each other's test sets.

The model was trained on 57,532 samples (15,000 problems) from the training
split, which fits a 2-CPU / 7 GB machine. Change `TRAIN_MAX_PROBLEMS` in
`src/config.py` to train on more.
