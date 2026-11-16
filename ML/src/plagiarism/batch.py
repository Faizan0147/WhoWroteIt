"""Compare submissions within an assignment and prepare results for storage """
from itertools import combinations
from typing import Dict, Iterable, List, Optional, Tuple

from ML.src.plagiarism.detector import (
    PLAGIARISM_ALERT_THRESHOLD, PairResult, SubmissionData,
    compare_submissions, submission_plagiarism_score,
)


def _same_student(a: SubmissionData, b: SubmissionData,
                  student_of: Optional[Dict[int, int]]) -> bool:
    if not student_of:
        return False
    sa, sb = student_of.get(a.submission_id), student_of.get(b.submission_id)
    return sa is not None and sa == sb


def compare_assignment(submissions: List[SubmissionData],
                       threshold: float = PLAGIARISM_ALERT_THRESHOLD,
                       student_of: Optional[Dict[int, int]] = None) -> List[PairResult]:
    """Compare every pair of submissions of one assignment.
    student_of maps submission_id -> student_id; a student's own files are not compared."""
    results = []
    for a, b in combinations(submissions, 2):
        if _same_student(a, b, student_of):
            continue
        results.append(compare_submissions(a, b, threshold))
    return results


def compare_new_submission(new: SubmissionData, existing: List[SubmissionData],
                           threshold: float = PLAGIARISM_ALERT_THRESHOLD,
                           student_of: Optional[Dict[int, int]] = None) -> List[PairResult]:
    """Compare one newly uploaded submission with the stored ones of the same assignment."""
    results = []
    for other in existing:
        if other.submission_id == new.submission_id or _same_student(new, other, student_of):
            continue
        results.append(compare_submissions(new, other, threshold))
    return results


def plagiarism_scores(results: List[PairResult],
                      submission_ids: Iterable[int]) -> Dict[int, float]:
    """submission_id -> highest pair score (0.0 if it was compared with nothing)."""
    return {sid: submission_plagiarism_score(results, sid) for sid in submission_ids}


def select_for_storage(results: List[PairResult], store_all: bool = False) -> List[PairResult]:
    """By default only flagged pairs are stored, which keeps the table small.
    The submissions.plagiarism_score is still computed from all pairs."""
    return results if store_all else [r for r in results if r.is_flagged]


def to_db_rows(result: PairResult) -> Tuple[dict, List[dict]]:
    """Return (similarity_results row, similarity_matched_functions rows).
    The matched rows need similarity_id from the inserted parent row."""
    row = {
        "submission_id_a": result.submission_id_a,
        "submission_id_b": result.submission_id_b,
        "similarity_score": result.similarity_score,
        "is_flagged": result.is_flagged,
    }
    matched = [
        {"function_id_a": m.function_id_a,
         "function_id_b": m.function_id_b,
         "function_similarity": m.function_similarity}
        for m in result.matched
    ]
    return row, matched