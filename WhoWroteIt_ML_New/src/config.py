"""
All settings in one place: folder paths, labels, feature names and the
model settings. Every other script imports this file.

The model settings are the ones the old WhoWroteIt model used. Keep them
unchanged so the old and new results stay comparable.
"""

from pathlib import Path

# ---------------------------------------------------------------- folders
ROOT = Path(__file__).resolve().parents[1]

RAW_ZIP = ROOT / "data" / "raw" / "python_dataset.zip"   # new dataset (untouched)
RAW_MEMBER = "python_dataset.jsonl"                       # the file inside the zip

OLD_TRAIN = ROOT / "data" / "old" / "train_deduplicated_exact_code.csv"
OLD_TEST = ROOT / "data" / "old" / "test.csv"

INTERIM_DIR = ROOT / "data" / "interim"        # temporary files, rebuilt each run
PROCESSED_DIR = ROOT / "data" / "processed"    # the final train/validation/test files
FEATURES_DIR = PROCESSED_DIR / "features"      # the 21 features for each split

NEW_MODEL_PATH = ROOT / "models" / "new_model.joblib"
OLD_MODEL_PATH = ROOT / "models" / "old_model.joblib"

REPORTS_DIR = ROOT / "reports"

SPLITS = ["train", "validation", "test"]

# ---------------------------------------------------------------- labels
HUMAN, AI = 0, 1

# Column in the raw file -> (source name, label).
# dsc_code is DeepSeek-Coder-Instruct 33B (checked in the dataset card).
CODE_FIELDS = {
    "human_code": ("human", HUMAN),
    "chatgpt_code": ("chatgpt", AI),
    "dsc_code": ("deepseek_coder", AI),
    "qwen_code": ("qwen", AI),
}
REQUIRED_FIELDS = ["hm_index", "docstring", *CODE_FIELDS]

# ---------------------------------------------------------------- splitting
RANDOM_STATE = 42
SPLIT_N_FOLDS = 20          # 20 equal folds ...
SPLIT_TRAIN_FOLDS = 14      # ... 14 for training   (70 %)
SPLIT_VAL_FOLDS = 3         # ...  3 for validation (15 %), the rest for test (15 %)

# The model is trained on this many problems from the training split
# (all their samples). Chosen to fit a 2-CPU / 7 GB machine.
TRAIN_MAX_PROBLEMS = 15000

# ---------------------------------------------------------------- features
ORIGINAL_FEATURES = [
    "character_count", "whitespace_ratio",
    "average_identifier_length", "function_count",
]
ADVANCED_FEATURES = [
    "full_comment_lines", "inline_comments", "comment_ratio", "blank_ratio",
    "avg_line_len", "max_line_len", "long_names", "snake_names",
    "single_char_names", "uniq_id_ratio", "return_count", "list_comp",
    "indent4", "trailing_ws", "spaced_ops", "compact_ops", "has_docstring",
]
NUMERIC_FEATURES = ORIGINAL_FEATURES + ADVANCED_FEATURES   # 21 features
TEXT_COLUMN = "function_code"                              # the raw code text

# ---------------------------------------------------------------- model
TFIDF_PARAMS = dict(analyzer="char", ngram_range=(2, 5),
                    max_features=60000, sublinear_tf=True)
LOGREG_PARAMS = dict(C=1.0, class_weight="balanced", max_iter=5000,
                     solver="liblinear", random_state=RANDOM_STATE)
THRESHOLD_FOLDS = 5          # cross-validation folds used to pick the threshold
