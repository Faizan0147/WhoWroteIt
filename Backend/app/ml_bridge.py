"""The one place the backend imports the analysis code that lives outside Backend/.

- ML/ (parsing, features, plagiarism) imports itself as `ML.src...`, so the repository root goes on the path.
- WhoWroteIt_ML_New/ (the classifier) imports itself as `src...`, so its folder goes on the path, but only
  when the classifier is first needed: it pulls in scikit-learn and pandas, which take seconds to load.

The rest of the backend imports from here and never touches sys.path. The deployed backend must include
both folders.
"""
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
CLASSIFIER_ROOT = REPO_ROOT / "WhoWroteIt_ML_New"

if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from ML.src.features.lexical_features import calculate_lexical_features
from ML.src.features.structural_features import extract_structural_features
from ML.src.parsing.function_extractor import FunctionInfo, extract_functions
from ML.src.parsing.source_parser import ParseResult, parse_source
from ML.src.plagiarism.batch import (
    compare_new_submission,
    select_for_storage,
    to_db_rows,
)
from ML.src.plagiarism.detector import PairResult, SubmissionData, prepare_submission


@lru_cache(maxsize=1)
def predict_code_function() -> Any:
    """Aayan's `predict_code(code, model="new")`, imported on first use."""
    if str(CLASSIFIER_ROOT) not in sys.path:
        sys.path.insert(0, str(CLASSIFIER_ROOT))
    from src.predictor import predict_code

    return predict_code


__all__ = [
    "FunctionInfo", "PairResult", "ParseResult", "SubmissionData", "calculate_lexical_features",
    "compare_new_submission", "extract_functions", "extract_structural_features", "parse_source",
    "predict_code_function", "prepare_submission", "select_for_storage", "to_db_rows",
]
