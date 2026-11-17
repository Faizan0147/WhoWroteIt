"""Admin-configurable thresholds (SR-27). Changes apply to later analyses only."""
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# key -> (default, minimum, maximum). The migration seeds the defaults; the database enforces the ranges.
CONFIG_RANGES: dict[str, tuple[str, float, float]] = {
    "CONFIDENCE_THRESHOLD": ("0.60", 0.50, 0.95),
    "PLAGIARISM_ALERT_THRESHOLD": ("70", 50, 100),
    "MAX_FILE_SIZE": ("5242880", 1024, 5242880),  # bytes; 5 MB is the SRS maximum
}

NUMBER_REGEX = r"^[0-9]+(\.[0-9]+)?$"


def value_in_range_sql() -> str:
    """CHECK expression: config_value is a number within its key's range.
    CASE guarantees the text-to-number cast only runs on values that look like numbers."""
    branches = " ".join(
        f"WHEN '{key}' THEN config_value::numeric BETWEEN {low} AND {high}"
        for key, (_, low, high) in CONFIG_RANGES.items())
    return (f"CASE WHEN config_value !~ '{NUMBER_REGEX}' THEN false "
            f"ELSE CASE config_key {branches} ELSE false END END")


class SystemConfig(Base):
    __tablename__ = "system_config"

    config_key: Mapped[str] = mapped_column(String(50), primary_key=True)
    config_value: Mapped[str] = mapped_column(String(50))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        CheckConstraint("config_key IN (" + ", ".join(f"'{k}'" for k in CONFIG_RANGES) + ")",
                        name="known_key"),
        CheckConstraint(value_in_range_sql(), name="value_in_range"),
    )
