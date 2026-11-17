"""Labelled training samples. Offline only: deliberately has no relationship to live submissions."""
from sqlalchemy import CheckConstraint, Identity, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

from .enums import dataset_t, label_t, language_t, split_t


class TrainingDataRecord(Base):
    __tablename__ = "training_data_records"

    record_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    source_dataset: Mapped[str] = mapped_column(dataset_t)
    code_snippet: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(label_t)
    language: Mapped[str] = mapped_column(language_t, server_default=text("'Python'"))
    split: Mapped[str] = mapped_column(split_t)

    __table_args__ = (CheckConstraint("btrim(code_snippet) <> ''", name="code_snippet_not_blank"),)
