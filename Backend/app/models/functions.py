"""Per-function records. Everything analytical is per function, not per file."""
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Identity, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

from .enums import label_t

if TYPE_CHECKING:
    from .submissions import Submission


class Function(Base):
    __tablename__ = "functions"

    function_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.submission_id", ondelete="CASCADE"), index=True)
    function_name: Mapped[str] = mapped_column(String(128))
    start_line: Mapped[int]
    end_line: Mapped[int]
    source_snippet: Mapped[str] = mapped_column(Text)

    submission: Mapped["Submission"] = relationship(back_populates="functions")
    features: Mapped["FeatureVector | None"] = relationship(
        back_populates="function", cascade="all, delete-orphan", passive_deletes=True)
    verdict: Mapped["ClassificationVerdict | None"] = relationship(
        back_populates="function", cascade="all, delete-orphan", passive_deletes=True)

    __table_args__ = (
        CheckConstraint("start_line >= 1", name="start_line_positive"),
        CheckConstraint("end_line >= start_line", name="line_range"),
    )


class FeatureVector(Base):
    """The 12 features of SR-12: 6 lexical, then 6 structural."""

    __tablename__ = "feature_vectors"

    feature_vector_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    function_id: Mapped[int] = mapped_column(
        ForeignKey("functions.function_id", ondelete="CASCADE"), unique=True)
    identifier_avg_length: Mapped[float]
    naming_convention_ratio: Mapped[float]
    comment_density: Mapped[float]
    docstring_present: Mapped[bool]
    avg_line_length: Mapped[float]
    empty_line_ratio: Mapped[float]
    ast_depth_avg: Mapped[float]
    ast_depth_max: Mapped[int]
    branching_factor: Mapped[float]
    nesting_depth_max: Mapped[int]
    decision_points: Mapped[int]
    params_per_function: Mapped[int]

    function: Mapped[Function] = relationship(back_populates="features")

    __table_args__ = (
        CheckConstraint("naming_convention_ratio BETWEEN 0 AND 1", name="naming_convention_ratio_range"),
        CheckConstraint("comment_density BETWEEN 0 AND 1", name="comment_density_range"),
        CheckConstraint("empty_line_ratio BETWEEN 0 AND 1", name="empty_line_ratio_range"),
        CheckConstraint(
            "identifier_avg_length >= 0 AND avg_line_length >= 0 AND ast_depth_avg >= 0"
            " AND ast_depth_max >= 0 AND branching_factor >= 0 AND nesting_depth_max >= 0"
            " AND decision_points >= 0 AND params_per_function >= 0",
            name="non_negative"),
    )


class ClassificationVerdict(Base):
    __tablename__ = "classification_verdicts"

    verdict_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    function_id: Mapped[int] = mapped_column(
        ForeignKey("functions.function_id", ondelete="CASCADE"), unique=True)
    # SR-18: every verdict records the model that produced it
    model_version: Mapped[str] = mapped_column(
        String(30), ForeignKey("model_versions.model_version", ondelete="RESTRICT"))
    predicted_label: Mapped[str] = mapped_column(label_t)
    confidence_score: Mapped[float]
    needs_review: Mapped[bool] = mapped_column(server_default=text("false"))  # SR-17
    classified_at: Mapped[datetime] = mapped_column(server_default=func.now())

    function: Mapped[Function] = relationship(back_populates="verdict")

    __table_args__ = (CheckConstraint("confidence_score BETWEEN 0 AND 1", name="confidence_score_range"),)
