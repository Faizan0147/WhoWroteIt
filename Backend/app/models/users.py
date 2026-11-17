from datetime import datetime

from sqlalchemy import CheckConstraint, Identity, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

from .enums import role_t

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(String(50))  # student ID for students
    email: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))  # salted hash only (SR-01)
    role: Mapped[str] = mapped_column(role_t)
    failed_login_count: Mapped[int] = mapped_column(server_default=text("0"))
    locked_until: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        # unique case-insensitively (SR-02)
        Index("uq_users_username_lower", func.lower(username), unique=True),
        Index("uq_users_email_lower", func.lower(email), unique=True),
        CheckConstraint(f"email ~ '{EMAIL_REGEX}'", name="email_format"),
        CheckConstraint("failed_login_count >= 0", name="failed_login_count_non_negative"),
    )
