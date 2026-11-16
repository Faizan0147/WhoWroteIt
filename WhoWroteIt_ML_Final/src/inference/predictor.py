from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

from WhoWroteIt_ML_Final.src.features.basic_features import calculate_basic_features
from WhoWroteIt_ML_Final.src.features.lexical_features import calculate_lexical_features
from WhoWroteIt_ML_Final.src.features.advanced_features import extract_advanced_features


ML_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_PATH = ML_ROOT / "models" / "whodunit_model.joblib"

BASIC_NAMES = [
    "total_lines", "non_empty_lines", "character_count",
    "function_count", "if_count", "for_count", "while_count",
    "comment_count", "identifier_count",
    "average_identifier_length", "keyword_count",
    "operator_count", "whitespace_ratio",
]

LEXICAL_NAMES = [
    "identifier_count", "average_identifier_length",
    "keyword_count", "operator_count", "whitespace_ratio",
]


def _to_feature_dict(result, names):
    if isinstance(result, dict):
        return result
    return dict(zip(names, result))


@lru_cache(maxsize=2)
def _load_bundle(model_path):
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {path}")
    return joblib.load(path)


def predict_code(code, model_path=None):
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Please provide non-empty Python code.")

    path = str(Path(model_path) if model_path else DEFAULT_MODEL_PATH)
    bundle = _load_bundle(path)

    basic = _to_feature_dict(
        calculate_basic_features(code), BASIC_NAMES
    )
    lexical = _to_feature_dict(
        calculate_lexical_features(code), LEXICAL_NAMES
    )
    advanced = extract_advanced_features(code)

    all_features = {**basic, **lexical, **advanced}

    row = {
        name: all_features[name]
        for name in bundle["numeric_features"]
    }
    row["function_code"] = code

    X = pd.DataFrame([row])
    pipeline = bundle["pipeline"]

    probabilities = pipeline.predict_proba(X)[0]
    classifier = pipeline.named_steps["classifier"]
    classes = list(classifier.classes_)

    ai_index = classes.index(1)
    ai_probability = float(probabilities[ai_index])
    threshold = float(bundle["threshold"])

    prediction = 1 if ai_probability >= threshold else 0

    return {
        "prediction": "AI-generated" if prediction == 1 else "Human-written",
        "label": prediction,
        "ai_probability": round(ai_probability, 4),
        "human_probability": round(1 - ai_probability, 4),
        "threshold": threshold,
    }

