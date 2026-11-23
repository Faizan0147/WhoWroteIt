import time
from datetime import date, datetime

import pytest

from app.analytics import generate_report


def sub(assignment_id=1, verdict="Human", score=0.0, escalated=False, day=1):
    return {
        "assignment_id": assignment_id,
        "upload_timestamp": datetime(2026, 11, day, 10, 0),
        "aggregate_verdict": verdict,
        "plagiarism_score": score,
        "is_escalated": escalated,
    }


DATA = [
    sub(verdict="Human", score=10.0),
    sub(verdict="AI_Generated", score=85.0, escalated=True),
    sub(verdict="AI_Generated", score=40.0),
    sub(verdict="Needs_Review", score=70.0),
    sub(verdict=None, score=None),                       # still pending
]


def test_counts_and_average():
    r = generate_report(DATA)
    assert r["total_submissions"] == 5
    assert r["verdict_counts"] == {"Human": 1, "AI_Generated": 2, "Needs_Review": 1, "Pending": 1}
    assert r["flagged_for_review"] == 3
    assert r["escalated_count"] == 1
    assert r["plagiarism_flagged_count"] == 2
    assert r["average_plagiarism_score"] == 51.25
    assert not r["is_empty"] and r["message"] == ""


def test_empty_report_has_message():
    r = generate_report([])
    assert r["is_empty"] and r["total_submissions"] == 0
    assert r["average_plagiarism_score"] is None
    assert "No submissions" in r["message"]


def test_filter_by_assignment():
    data = DATA + [sub(assignment_id=2, verdict="AI_Generated", score=90.0)]
    assert generate_report(data, assignment_id=2)["total_submissions"] == 1
    assert generate_report(data, assignment_id=3)["is_empty"]


def test_date_range_is_inclusive():
    data = [sub(day=1), sub(day=5), sub(day=9)]
    r = generate_report(data, date_from=date(2026, 11, 1), date_to=date(2026, 11, 5))
    assert r["total_submissions"] == 2


def test_invalid_date_range_raises():
    with pytest.raises(ValueError):
        generate_report(DATA, date_from=date(2026, 11, 9), date_to=date(2026, 11, 1))


def test_only_owned_assignments_are_counted():
    data = [sub(assignment_id=1), sub(assignment_id=2)]
    assert generate_report(data, owned_assignment_ids={1})["total_submissions"] == 1
    assert generate_report(data, assignment_id=2, owned_assignment_ids={1})["is_empty"]


def test_threshold_is_configurable():
    assert generate_report(DATA, plagiarism_threshold=90.0)["plagiarism_flagged_count"] == 0


def test_large_semester_is_fast():
    data = [sub(verdict="Human", score=float(i % 100), day=1 + i % 28) for i in range(20000)]
    start = time.perf_counter()
    r = generate_report(data)
    assert r["total_submissions"] == 20000
    assert time.perf_counter() - start < 5.0