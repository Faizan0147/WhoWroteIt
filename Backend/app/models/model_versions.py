from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ModelVersion(Base):
    """One trained classifier. Earlier versions are kept (SR-26)."""

    __tablename__ = "model_versions"

    model_version: Mapped[str] = mapped_column(String(30), primary_key=True)  # e.g. rf_v1.2
    trained_at: Mapped[datetime] = mapped_column(server_default=func.now())
    trained_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    accuracy: Mapped[float | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("false"))

    __table_args__ = (
        CheckConstraint("accuracy BETWEEN 0 AND 1", name="accuracy_range"),
        # at most one active model
        Index("uq_model_versions_one_active", "is_active", unique=True,
              postgresql_where=text("is_active")),
    )
