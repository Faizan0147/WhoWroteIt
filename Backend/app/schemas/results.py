"""Analysis results for instructors: queue, submission detail, function detail (SR-19 to SR-22)."""
from datetime import datetime

from pydantic import BaseModel, Field

from .common import Label, OrmModel, SubmissionStatus, Verdict


class QueueItem(OrmModel):
    submission_id: int
    student_id: int
    student_username: str
    filename: str
    upload_timestamp: datetime
    status: SubmissionStatus
    aggregate_verdict: Verdict | None = Field(description="Null while Pending")
    aggregate_confidence: float | None = Field(description="0.0 - 1.0, length-weighted (SR-19)")
    plagiarism_score: float | None = Field(description="0 - 100, highest pair score (SR-15)")
    flagged_function_count: int
    needs_review_function_count: int
    is_escalated: bool
    upload_count: int = Field(description="How many files this student uploaded for the assignment")


class QueuePage(BaseModel):
    """Sorted by risk (SR-20): most flagged functions, highest plagiarism score, most Needs_Review functions,
    oldest upload. Pending submissions come last. `total` counts all matching rows, ignoring limit/offset."""

    items: list[QueueItem]
    total: int


class FeatureValues(OrmModel):
    """The 12 features used for the verdict (SR-12, SR-22)."""

    identifier_avg_length: float
    naming_convention_ratio: float
    comment_density: float
    docstring_present: bool
    avg_line_length: float
    empty_line_ratio: float
    ast_depth_avg: float
    ast_depth_max: int
    branching_factor: float
    nesting_depth_max: int
    decision_points: int
    params_per_function: int


class FunctionVerdictOut(OrmModel):
    predicted_label: Label
    confidence_score: float = Field(description="0.0 - 1.0")
    needs_review: bool = Field(description="True when confidence is below the threshold (SR-17)")
    flagged: bool = Field(description="AI_Generated and not needs_review: highlight in the UI")
    model_version: str
    classified_at: datetime


class FunctionSummary(OrmModel):
    function_id: int
    function_name: str
    start_line: int
    end_line: int
    verdict: FunctionVerdictOut | None = Field(description="Null until classified")


class MatchedFunctionOut(BaseModel):
    function_id: int = Field(description="Function in this submission")
    other_function_id: int
    other_function_name: str
    function_similarity: float = Field(description="0 - 100")


class SimilarityPairOut(BaseModel):
    other_submission_id: int
    other_student_username: str
    similarity_score: float = Field(description="0 - 100")
    is_flagged: bool = Field(description="similarity_score >= PLAGIARISM_ALERT_THRESHOLD")
    matched_functions: list[MatchedFunctionOut]


class SubmissionDetail(BaseModel):
    submission_id: int
    assignment_id: int
    student_id: int
    student_username: str
    filename: str
    upload_timestamp: datetime
    status: SubmissionStatus
    is_processing: bool = Field(description="True while Pending: show a processing state, poll /status")
    aggregate_verdict: Verdict | None
    aggregate_confidence: float | None
    plagiarism_score: float | None
    is_escalated: bool
    scoring_note: str | None = Field(
        description="Set when function-level scoring was not possible, e.g. no functions (SR-13)")
    source_code: str
    functions: list[FunctionSummary]
    similar_submissions: list[SimilarityPairOut]


class FunctionDetail(BaseModel):
    function_id: int
    submission_id: int
    function_name: str
    start_line: int
    end_line: int
    source_snippet: str
    features: FeatureValues | None
    verdict: FunctionVerdictOut | None
    matches: list[MatchedFunctionOut]
