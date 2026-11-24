from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from .users import User


class Assignment(Base):
    __tablename__ = "assignments"

    assignment_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    # RESTRICT: an instructor with assignments cannot be deleted
    instructor_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    due_date: Mapped[datetime | None]

    instructor: Mapped["User"] = relationship()

    @property
    def instructor_username(self) -> str:
        return self.instructor.username

    __table_args__ = (
        CheckConstraint("btrim(title) <> ''", name="title_not_blank"),
        # One instructor cannot have two assignments with the same title (any case); others may reuse it
        Index("uq_assignments_instructor_id_title_lower", instructor_id, func.lower(title), unique=True),
    )
