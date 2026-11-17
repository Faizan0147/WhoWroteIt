"""Plagiarism results between two submissions of the same assignment (SR-14, SR-15)."""
from sqlalchemy import CheckConstraint, ForeignKey, Identity, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SimilarityResult(Base):
    __tablename__ = "similarity_results"

    similarity_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    submission_id_a: Mapped[int] = mapped_column(ForeignKey("submissions.submission_id", ondelete="CASCADE"))
    # indexed separately: lookups by the second submission cannot use the (a, b) unique index
    submission_id_b: Mapped[int] = mapped_column(
        ForeignKey("submissions.submission_id", ondelete="CASCADE"), index=True)
    similarity_score: Mapped[float]
    is_flagged: Mapped[bool] = mapped_column(server_default=text("false"))

    __table_args__ = (
        UniqueConstraint("submission_id_a", "submission_id_b"),
        # each pair is stored once, smaller id first
        CheckConstraint("submission_id_a < submission_id_b", name="pair_order"),
        CheckConstraint("similarity_score BETWEEN 0 AND 100", name="similarity_score_range"),
    )


class SimilarityMatchedFunction(Base):
    __tablename__ = "similarity_matched_functions"

    similarity_id: Mapped[int] = mapped_column(
        # explicit name: the generated one is over PostgreSQL's 63-character limit
        ForeignKey("similarity_results.similarity_id", ondelete="CASCADE",
                   name="fk_similarity_matched_functions_similarity_id"), primary_key=True)
    function_id_a: Mapped[int] = mapped_column(
        ForeignKey("functions.function_id", ondelete="CASCADE"), primary_key=True, index=True)
    function_id_b: Mapped[int] = mapped_column(
        ForeignKey("functions.function_id", ondelete="CASCADE"), primary_key=True, index=True)
    function_similarity: Mapped[float]

    __table_args__ = (
        CheckConstraint("function_similarity BETWEEN 0 AND 100", name="function_similarity_range"),
    )
