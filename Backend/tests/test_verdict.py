"""File verdict rule and confidence mapping (SR-16, SR-17, SR-19). No database."""
import pytest

from app.analysis.classifier import Prediction, to_prediction
from app.analysis.verdict import (
    FunctionResult,
    file_verdict,
    needs_review,
    submission_status,
)

AI = FunctionResult("AI_Generated", 0.9, 10, needs_review=False)       # flagged
UNSURE = FunctionResult("AI_Generated", 0.5, 10, needs_review=True)    # below threshold: review, not flagged
HUMAN = FunctionResult("Human", 0.8, 10, needs_review=False)
HUMAN_UNSURE = FunctionResult("Human", 0.55, 10, needs_review=True)


@pytest.mark.parametrize("functions, verdict", [
    ([HUMAN], "Human"),
    ([HUMAN, HUMAN], "Human"),
    ([AI], "AI_Generated"),
    ([HUMAN, AI], "AI_Generated"),
    ([UNSURE, AI], "AI_Generated"),            # one flagged function decides
    ([UNSURE], "Needs_Review"),
    ([HUMAN, UNSURE], "Needs_Review"),
    ([HUMAN_UNSURE], "Needs_Review"),
    ([HUMAN, HUMAN_UNSURE, UNSURE], "Needs_Review"),
])
def test_sr19_truth_table(functions, verdict):
    assert file_verdict(functions)[0] == verdict


def test_sr13_no_functions_needs_review_without_confidence():
    assert file_verdict([]) == ("Needs_Review", None)


def test_sr19_confidence_is_line_weighted_mean():
    short = FunctionResult("Human", 0.6, 1, False)
    long = FunctionResult("Human", 0.9, 9, False)
    assert file_verdict([short, long])[1] == pytest.approx((0.6 * 1 + 0.9 * 9) / 10)


def test_zero_line_function_still_counts_once():
    assert file_verdict([FunctionResult("Human", 0.7, 0, False)])[1] == 0.7


@pytest.mark.parametrize("confidence, threshold, review", [(0.59, 0.60, True), (0.60, 0.60, False),
                                                            (0.95, 0.95, False), (0.0, 0.5, True)])
def test_sr17_threshold_boundary(confidence, threshold, review):
    assert needs_review(confidence, threshold) is review


@pytest.mark.parametrize("p, expected", [
    (0.90, Prediction("AI_Generated", 0.90)),
    (0.33, Prediction("AI_Generated", 0.33)),    # at the model threshold: AI, but low confidence
    (0.32, Prediction("Human", 0.68)),
    (0.00, Prediction("Human", 1.00)),
])
def test_sr16_confidence_is_probability_of_the_chosen_label(p, expected):
    got = to_prediction(p, 0.33)
    assert got.label == expected.label and got.confidence == pytest.approx(expected.confidence)


def test_borderline_ai_call_is_reviewed_not_flagged():
    prediction = to_prediction(0.45, 0.33)
    assert prediction.label == "AI_Generated" and needs_review(prediction.confidence, 0.60)


def test_status_follows_verdict():
    assert submission_status("Needs_Review") == "Needs_Review"
    assert submission_status("Human") == submission_status("AI_Generated") == "Processed"
