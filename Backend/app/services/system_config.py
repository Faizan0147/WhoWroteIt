"""Reads admin-configurable values (SR-27) at the moment they are used, so a change applies to the next
upload or analysis without a restart."""
from sqlalchemy.orm import Session

from app.models import CONFIG_RANGES, SystemConfig


def get_value(db: Session, key: str) -> str:
    """The stored value, or the default if the row is missing."""
    row = db.get(SystemConfig, key)
    return row.config_value if row is not None else CONFIG_RANGES[key][0]


def max_file_size(db: Session) -> int:
    """Upload limit in bytes (SR-07)."""
    return int(float(get_value(db, "MAX_FILE_SIZE")))


def plagiarism_alert_threshold(db: Session) -> float:
    """Plagiarism alert threshold score (SR-27)."""
    return float(get_value(db, "PLAGIARISM_ALERT_THRESHOLD"))
