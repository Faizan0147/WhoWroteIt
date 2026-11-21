"""Instructor views of analysis results (SR-20 to SR-22). Read only; access is checked by the routes."""
from sqlalchemy import Integer, and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.models import (
    ClassificationVerdict,
    Function,
    SimilarityMatchedFunction,
    SimilarityResult,
    Submission,
    User,
)
from app.schemas.results import (
    FeatureValues,
    FunctionDetail,
    FunctionSummary,
    FunctionVerdictOut,
    MatchedFunctionOut,
    QueueItem,
    QueuePage,
    SimilarityPairOut,
    SubmissionDetail,
)

NO_FUNCTIONS_NOTE = ("No function definitions were found, so function-level scoring was not possible. "
                     "Review the file manually.")


# ---- queue (SR-20) --------------------------------------------------------------------------

def queue(db: Session, assignment_id: int, *, verdict: str | None, status: str | None, latest_only: bool,
          limit: int, offset: int) -> QueuePage:
    """Sorted by risk: most flagged functions, highest plagiarism score, most Needs_Review functions, oldest
    upload. Pending submissions come last. By default only each student's latest upload is listed."""
    flagged = func.count(ClassificationVerdict.verdict_id).filter(
        and_(ClassificationVerdict.predicted_label == "AI_Generated", ClassificationVerdict.needs_review.is_(False)))
    review = func.count(ClassificationVerdict.verdict_id).filter(ClassificationVerdict.needs_review.is_(True))
    counts = (select(Function.submission_id, flagged.label("flagged"), review.label("review"))
              .join(ClassificationVerdict, ClassificationVerdict.function_id == Function.function_id)
              .group_by(Function.submission_id).subquery())

    per_student = (Submission.student_id,)
    ranked = (select(
        Submission.submission_id,
        func.row_number().over(partition_by=per_student,
                               order_by=(Submission.upload_timestamp.desc(), Submission.submission_id.desc()))
        .label("newest"),
        func.count().over(partition_by=per_student).label("upload_count"))
        .where(Submission.assignment_id == assignment_id).subquery())

    flagged_count = func.coalesce(counts.c.flagged, 0)
    review_count = func.coalesce(counts.c.review, 0)
    query = (select(Submission, User.username, ranked.c.upload_count,
                    flagged_count.label("flagged"), review_count.label("review"))
             .join(ranked, ranked.c.submission_id == Submission.submission_id)
             .join(User, User.user_id == Submission.student_id)
             .outerjoin(counts, counts.c.submission_id == Submission.submission_id))
    if latest_only:
        query = query.where(ranked.c.newest == 1)
    if verdict is not None:
        query = query.where(Submission.aggregate_verdict == verdict)
    if status is not None:
        query = query.where(Submission.status == status)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(
        case((Submission.status == "Pending", 1), else_=0).cast(Integer),
        flagged_count.desc(),
        Submission.plagiarism_score.desc().nulls_last(),
        review_count.desc(),
        Submission.upload_timestamp.asc(),
        Submission.submission_id.asc(),
    ).limit(limit).offset(offset)).all()

    items = [QueueItem(
        submission_id=sub.submission_id, student_id=sub.student_id, student_username=username,
        filename=sub.filename, upload_timestamp=sub.upload_timestamp, status=sub.status,
        aggregate_verdict=sub.aggregate_verdict, aggregate_confidence=sub.aggregate_confidence,
        plagiarism_score=sub.plagiarism_score, flagged_function_count=n_flagged,
        needs_review_function_count=n_review, is_escalated=sub.is_escalated, upload_count=uploads,
    ) for sub, username, uploads, n_flagged, n_review in rows]
    return QueuePage(items=items, total=total)


# ---- shared pieces --------------------------------------------------------------------------

def _verdict_out(verdict: ClassificationVerdict | None) -> FunctionVerdictOut | None:
    if verdict is None:
        return None
    return FunctionVerdictOut(
        predicted_label=verdict.predicted_label, confidence_score=verdict.confidence_score,
        needs_review=verdict.needs_review,
        flagged=verdict.predicted_label == "AI_Generated" and not verdict.needs_review,
        model_version=verdict.model_version, classified_at=verdict.classified_at)


def _matches(db: Session, function_ids: list[int]) -> dict[int, list[tuple[int, MatchedFunctionOut]]]:
    """function_id -> [(similarity_id, match)], each match seen from that function's side."""
    if not function_ids:
        return {}
    other = aliased(Function)
    m = SimilarityMatchedFunction
    rows = db.execute(
        select(m.similarity_id, m.function_id_a, m.function_id_b, m.function_similarity, other.function_id,
               other.function_name)
        .join(other, or_(and_(m.function_id_a.in_(function_ids), other.function_id == m.function_id_b),
                         and_(m.function_id_b.in_(function_ids), other.function_id == m.function_id_a)))
        .order_by(m.function_similarity.desc())).all()
    out: dict[int, list[tuple[int, MatchedFunctionOut]]] = {}
    for similarity_id, a, b, score, other_id, other_name in rows:
        mine = a if other_id == b else b
        out.setdefault(mine, []).append((similarity_id, MatchedFunctionOut(
            function_id=mine, other_function_id=other_id, other_function_name=other_name,
            function_similarity=score)))
    return out


# ---- submission detail (SR-21) --------------------------------------------------------------

def submission_detail(db: Session, submission: Submission) -> SubmissionDetail:
    functions = list(db.scalars(select(Function).where(Function.submission_id == submission.submission_id)
                                .options(selectinload(Function.verdict)).order_by(Function.start_line)))
    student = db.get(User, submission.student_id)

    pairs = db.execute(
        select(SimilarityResult, User.username, Submission.submission_id)
        .join(Submission, or_(
            and_(SimilarityResult.submission_id_a == submission.submission_id,
                 Submission.submission_id == SimilarityResult.submission_id_b),
            and_(SimilarityResult.submission_id_b == submission.submission_id,
                 Submission.submission_id == SimilarityResult.submission_id_a)))
        .join(User, User.user_id == Submission.student_id)
        .order_by(SimilarityResult.similarity_score.desc())).all()
    matches_by_function = _matches(db, [f.function_id for f in functions])
    similar = []
    for pair, other_username, other_id in pairs:
        matched = [match for per_function in matches_by_function.values()
                   for similarity_id, match in per_function if similarity_id == pair.similarity_id]
        similar.append(SimilarityPairOut(
            other_submission_id=other_id, other_student_username=other_username,
            similarity_score=pair.similarity_score, is_flagged=pair.is_flagged, matched_functions=matched))

    analysed = submission.status != "Pending"
    return SubmissionDetail(
        submission_id=submission.submission_id, assignment_id=submission.assignment_id,
        student_id=submission.student_id, student_username=student.username if student else "",
        filename=submission.filename, upload_timestamp=submission.upload_timestamp, status=submission.status,
        is_processing=not analysed, aggregate_verdict=submission.aggregate_verdict,
        aggregate_confidence=submission.aggregate_confidence, plagiarism_score=submission.plagiarism_score,
        is_escalated=submission.is_escalated,
        scoring_note=NO_FUNCTIONS_NOTE if analysed and not functions else None,
        source_code=submission.source_code,
        functions=[FunctionSummary(function_id=f.function_id, function_name=f.function_name,
                                   start_line=f.start_line, end_line=f.end_line, verdict=_verdict_out(f.verdict))
                   for f in functions],
        similar_submissions=similar)


# ---- function detail (SR-22) ----------------------------------------------------------------

def function_detail(db: Session, function: Function) -> FunctionDetail:
    return FunctionDetail(
        function_id=function.function_id, submission_id=function.submission_id,
        function_name=function.function_name, start_line=function.start_line, end_line=function.end_line,
        source_snippet=function.source_snippet,
        features=FeatureValues.model_validate(function.features) if function.features else None,
        verdict=_verdict_out(function.verdict),
        matches=[match for _, match in _matches(db, [function.function_id]).get(function.function_id, [])])
