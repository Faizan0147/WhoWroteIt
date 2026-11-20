"""Per-function classification (SR-16, SR-17, SR-18).

The model gives the probability p that a function is AI-generated and labels it AI when p reaches its own
threshold. Confidence is the probability of the label it chose: p for AI, 1 - p for Human. A function whose
confidence is below the admin's CONFIDENCE_THRESHOLD is Needs_Review rather than flagged (SR-17), so a
borderline AI call never counts against a student.
"""
import logging
import textwrap
from dataclasses import dataclass
from typing import Protocol

from app.ml_bridge import predict_code_function

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Prediction:
    label: str          # "Human" or "AI_Generated"
    confidence: float   # 0..1, probability of `label`
    valid: bool = True  # False when the model could not read the function


class Classifier(Protocol):
    version: str        # stored with every verdict (SR-18)
    accuracy: float | None

    def predict(self, code: str) -> Prediction: ...


UNREADABLE = Prediction(label="Human", confidence=0.0, valid=False)  # always Needs_Review


def to_prediction(ai_probability: float, threshold: float) -> Prediction:
    if ai_probability >= threshold:
        return Prediction("AI_Generated", ai_probability)
    return Prediction("Human", 1.0 - ai_probability)


class TrainedClassifier:
    """Aayan's logistic-regression model on character TF-IDF + 21 style features (WhoWroteIt_ML_New)."""

    version = "lr_tfidf_new_v1"
    accuracy = 0.9418  # WhoWroteIt_ML_New/reports/final_recommendation.md, held-out test set

    def __init__(self) -> None:
        self._predict = predict_code_function()

    def predict(self, code: str) -> Prediction:
        result = self._predict(textwrap.dedent(code), model="new")  # methods arrive indented
        if result.get("ai_probability") is None:
            logger.warning("Classifier could not read a function: %s", result.get("error"))
            return UNREADABLE
        return to_prediction(float(result["ai_probability"]), float(result["threshold"]))
