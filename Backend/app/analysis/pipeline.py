"""Analyse one Pending submission in a single transaction (SR-10 to SR-19).

1. Parse the stored source and isolate every top-level function and method (SR-10, SR-11).
2. Per function: store it, its 12 features (SR-12) and its classification (SR-16 to SR-18).
3. Compare its functions with other students' analysed submissions of the same assignment (SR-14, SR-15).
4. Derive the file verdict (SR-19) and mark the submission Processed or Needs_Review (SR-13).

Analyses of the same assignment run one at a time (a PostgreSQL advisory lock), so two uploads arriving
together are still compared with each other. Nothing here logs submitted code (SR-30).
"""
import logging

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.analysis import features
from app.analysis.classifier import Classifier
from app.analysis.verdict import (
    FunctionResult,
    file_verdict,
    needs_review,
    submission_status,
)
from app.ml_bridge import (
    FunctionInfo,
    SubmissionData,
    compare_new_submission,
    extract_functions,
    parse_source,
    prepare_submission,
    select_for_storage,
    to_db_rows,
)
from app.models import (
    ClassificationVerdict,
    FeatureVector,
    Function,
    ModelVersion,
    SimilarityMatchedFunction,
    SimilarityResult,
    Submission,
)
from app.services.system_config import get_value

logger = logging.getLogger(__name__)

FUNCTION_NAME_MAX = 128


def _functions_of(source: str) -> list[FunctionInfo]:
    parsed = parse_source(source)
    return extract_functions(source, parsed.tree) if parsed.is_valid else []


def ensure_model_version(db: Session, classifier: Classifier) -> None:
    """Verdicts reference model_versions (SR-18). Register the bundled model the first time it is used, and
    make it active if no model is active yet."""
    if db.get(ModelVersion, classifier.version) is not None:
        return
    has_active = db.scalar(select(ModelVersion.model_version).where(ModelVersion.is_active)) is not None
    db.add(ModelVersion(model_version=classifier.version, accuracy=classifier.accuracy, is_active=not has_active))
    db.flush()


def _prepared_existing(db: Session, other: Submission) -> SubmissionData:
    """Re-parse a stored submission and pair each function with its stored function_id by line range."""
    ids = {(f.start_line, f.end_line): f.function_id
           for f in db.scalars(select(Function).where(Function.submission_id == other.submission_id))}
    pairs = [(ids[(i.start_line, i.end_line)], i) for i in _functions_of(other.source_code)
             if (i.start_line, i.end_line) in ids]
    return prepare_submission(other.submission_id, pairs)


def _compare(db: Session, submission: Submission, new_functions: list[tuple[int, FunctionInfo]],
             threshold: float) -> float:
    """Store flagged pairs and return this submission's score (highest pair, 0 if none). Other submissions'
    scores are raised when this upload is their closest match."""
    others = list(db.scalars(select(Submission).where(
        Submission.assignment_id == submission.assignment_id,
        Submission.submission_id != submission.submission_id,
        Submission.student_id != submission.student_id,  # a student's own uploads are not compared
        Submission.status != "Pending")))
    if not others or not new_functions:
        return 0.0
    by_id = {o.submission_id: o for o in others}
    results = compare_new_submission(prepare_submission(submission.submission_id, new_functions),
                                     [_prepared_existing(db, o) for o in others], threshold)

    for result in select_for_storage(results):
        row, matched = to_db_rows(result)
        similarity = SimilarityResult(**{**row, "similarity_score": round(row["similarity_score"], 2)})
        db.add(similarity)
        db.flush()
        db.add_all(SimilarityMatchedFunction(similarity_id=similarity.similarity_id,
                                             **{**m, "function_similarity": round(m["function_similarity"], 2)})
                   for m in matched)

    best = 0.0
    for result in results:
        score = round(result.similarity_score, 2)
        best = max(best, score)
        other_id = result.submission_id_b if result.submission_id_a == submission.submission_id \
            else result.submission_id_a
        other = by_id[other_id]
        other.plagiarism_score = max(other.plagiarism_score or 0.0, score)
    return best


def analyze(db: Session, submission_id: int, classifier: Classifier) -> bool:
    """Analyse a Pending submission and commit. Returns False if it was missing or already analysed."""
    submission = db.get(Submission, submission_id, with_for_update=True)
    if submission is None or submission.status != "Pending":
        db.rollback()
        return False
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": submission.assignment_id})

    confidence_threshold = float(get_value(db, "CONFIDENCE_THRESHOLD"))
    plagiarism_threshold = float(get_value(db, "PLAGIARISM_ALERT_THRESHOLD"))
    ensure_model_version(db, classifier)

    results: list[FunctionResult] = []
    new_functions: list[tuple[int, FunctionInfo]] = []
    for info in _functions_of(submission.source_code):
        function = Function(submission_id=submission.submission_id,
                            function_name=info.qualified_name[:FUNCTION_NAME_MAX],
                            start_line=info.start_line, end_line=info.end_line, source_snippet=info.snippet)
        db.add(function)
        db.flush()
        try:
            db.add(FeatureVector(function_id=function.function_id, **features.compute(info)))
        except (ValueError, SyntaxError, RecursionError) as exc:
            logger.warning("Features skipped for function %s: %s", function.function_id, type(exc).__name__)

        prediction = classifier.predict(info.snippet)
        review = not prediction.valid or needs_review(prediction.confidence, confidence_threshold)
        db.add(ClassificationVerdict(function_id=function.function_id, model_version=classifier.version,
                                     predicted_label=prediction.label,
                                     confidence_score=round(prediction.confidence, 4), needs_review=review))
        results.append(FunctionResult(prediction.label, prediction.confidence,
                                      info.end_line - info.start_line + 1, review))
        new_functions.append((function.function_id, info))

    submission.plagiarism_score = _compare(db, submission, new_functions, plagiarism_threshold)
    verdict, confidence = file_verdict(results)
    submission.aggregate_verdict = verdict
    submission.aggregate_confidence = confidence
    submission.status = submission_status(verdict)
    db.commit()
    return True


def mark_failed(db: Session, submission_id: int) -> None:
    """An analysis that crashed leaves the file for the instructor to review instead of Pending forever."""
    submission = db.get(Submission, submission_id)
    if submission is not None and submission.status == "Pending":
        submission.status = "Needs_Review"
        submission.aggregate_verdict = "Needs_Review"
        db.commit()
