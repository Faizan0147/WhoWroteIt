"""
Prediction: use a trained model on any piece of Python code.

    from src.predictor import predict_code
    predict_code("def add(a, b):\n    return a + b\n")          # new model
    predict_code(code, model="old")                            # old model

    echo "def f(x): return x" | python -m src.predictor          # from a terminal

Returns a dictionary:
    prediction         "AI-generated", "Human-written" or "Invalid input"
    label              1 (AI), 0 (Human) or None
    ai_probability     0..1, or None
    human_probability  0..1, or None
    threshold          the model's own threshold (new 0.33, old 0.52)
    model              "new" or "old"
    error              None, or why the input was rejected

Empty input, None, whitespace and code that is not valid Python are rejected
with prediction "Invalid input" (strict=True raises ValueError instead).
"""

import warnings
from functools import lru_cache

import joblib
import pandas as pd

from src import config
from src.build_features import extract_numeric_features

MODEL_PATHS = {"new": config.NEW_MODEL_PATH, "old": config.OLD_MODEL_PATH}
DEFAULT_MODEL = "new"


@lru_cache(maxsize=2)
def load_model(name):
    path = MODEL_PATHS[name]
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {path}")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return joblib.load(path)


def _invalid(message, threshold, model, strict):
    if strict:
        raise ValueError(message)
    return {"prediction": "Invalid input", "label": None,
            "ai_probability": None, "human_probability": None,
            "threshold": threshold, "model": model, "error": message}


def predict_code(code, model=DEFAULT_MODEL, strict=False):
    """Classify one Python code string as Human-written (0) or AI-generated (1)."""
    bundle = load_model(model)
    threshold = float(bundle["threshold"])

    if code is None:
        return _invalid("No code provided (None).", threshold, model, strict)
    if not isinstance(code, str):
        return _invalid(f"Code must be a string, got {type(code).__name__}.",
                        threshold, model, strict)
    if not code.strip():
        return _invalid("Please provide non-empty Python code.", threshold,
                        model, strict)
    try:
        features = extract_numeric_features(code)
    except (ValueError, SyntaxError, RecursionError, MemoryError):
        return _invalid("Input is not valid Python code.", threshold, model,
                        strict)

    medians = bundle.get("numeric_medians") or {}
    row = {name: features[name] for name in bundle["numeric_features"]}
    for name, value in row.items():
        if value is None or pd.isna(value):
            row[name] = medians.get(name, 0.0)
    row[bundle.get("text_column", config.TEXT_COLUMN)] = code

    pipeline = bundle["pipeline"]
    classes = list(pipeline.named_steps["classifier"].classes_)
    ai_probability = float(pipeline.predict_proba(pd.DataFrame([row]))[0][
        classes.index(1)])
    label = 1 if ai_probability >= threshold else 0
    return {
        "prediction": "AI-generated" if label == 1 else "Human-written",
        "label": label,
        "ai_probability": round(ai_probability, 4),
        "human_probability": round(1 - ai_probability, 4),
        "threshold": threshold,
        "model": model,
        "error": None,
    }


if __name__ == "__main__":
    import json
    import sys

    source = sys.stdin.read()
    print(json.dumps(predict_code(source), indent=2))
