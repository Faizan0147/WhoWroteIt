"""Analytics report calculations 
Pure functions: they take submission rows (dicts) and return the report."""
from collections.abc import Iterable
from datetime import date, datetime

VERDICTS = ("Human", "AI_Generated", "Needs_Review")
PLAGIARISM_ALERT_THRESHOLD = 70.0


def _to_date(value) -> date:
    return value.date() if isinstance(value, datetime) else value


def filter_submissions(submissions: Iterable[dict],
                       assignment_id: int | None = None,
                       date_from=None, date_to=None,
                       owned_assignment_ids: set[int] | None = None) -> list:
    if date_from and date_to and _to_date(date_from) > _to_date(date_to):
        raise ValueError("The start date must be on or before the end date.")

    rows = []
    for s in submissions:
        if owned_assignment_ids is not None and s["assignment_id"] not in owned_assignment_ids:
            continue
        if assignment_id is not None and s["assignment_id"] != assignment_id:
            continue
        day = _to_date(s["upload_timestamp"])
        if date_from and day < _to_date(date_from):
            continue
        if date_to and day > _to_date(date_to):
            continue
        rows.append(s)
    return rows


def generate_report(submissions: Iterable[dict],
                    assignment_id: int | None = None,
                    date_from=None, date_to=None,
                    owned_assignment_ids: set[int] | None = None,
                    plagiarism_threshold: float = PLAGIARISM_ALERT_THRESHOLD) -> dict:
    rows = filter_submissions(submissions, assignment_id, date_from, date_to,
                              owned_assignment_ids)

    verdict_counts = {v: 0 for v in VERDICTS}
    verdict_counts["Pending"] = 0
    for s in rows:
        verdict = s.get("aggregate_verdict")
        verdict_counts[verdict if verdict in VERDICTS else "Pending"] += 1

    scores = [s["plagiarism_score"] for s in rows if s.get("plagiarism_score") is not None]
    average = round(sum(scores) / len(scores), 2) if scores else None

    return {
        "total_submissions": len(rows),
        "verdict_counts": verdict_counts,
        "flagged_for_review": verdict_counts["AI_Generated"] + verdict_counts["Needs_Review"],
        "escalated_count": sum(1 for s in rows if s.get("is_escalated")),
        "plagiarism_flagged_count": sum(1 for sc in scores if sc >= plagiarism_threshold),
        "average_plagiarism_score": average,
        "is_empty": not rows,
        "message": "No submissions found for the selected assignment or period." if not rows else "",
    }