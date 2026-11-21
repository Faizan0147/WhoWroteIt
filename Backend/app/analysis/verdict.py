"""File-level verdict from the function verdicts (SR-17, SR-19). Pure functions, no database."""
from dataclasses import dataclass


@dataclass(frozen=True)
class FunctionResult:
    label: str          # "Human" or "AI_Generated"
    confidence: float   # 0..1
    lines: int          # end_line - start_line + 1, the weight in the file confidence
    needs_review: bool


def needs_review(confidence: float, threshold: float) -> bool:
    """SR-17: below the confidence threshold, a function is not flagged but sent for review."""
    return confidence < threshold


def is_flagged(result: FunctionResult) -> bool:
    return result.label == "AI_Generated" and not result.needs_review


def file_verdict(results: list[FunctionResult]) -> tuple[str, float | None]:
    """SR-19: AI_Generated if any function is flagged; otherwise Needs_Review if any function needs review;
    otherwise Human. Confidence is the line-weighted mean of the function confidences.
    No functions (SR-13): Needs_Review with no confidence."""
    if not results:
        return "Needs_Review", None
    if any(is_flagged(r) for r in results):
        verdict = "AI_Generated"
    elif any(r.needs_review for r in results):
        verdict = "Needs_Review"
    else:
        verdict = "Human"
    total_lines = sum(max(1, r.lines) for r in results)
    confidence = sum(r.confidence * max(1, r.lines) for r in results) / total_lines
    return verdict, round(confidence, 4)


def submission_status(verdict: str) -> str:
    """Needs_Review files are marked for the instructor's attention; the rest are Processed."""
    return "Needs_Review" if verdict == "Needs_Review" else "Processed"
