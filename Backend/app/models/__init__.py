"""SQLAlchemy models. Importing this package registers every table on Base.metadata (used by Alembic)."""
from .assignments import Assignment
from .functions import ClassificationVerdict, FeatureVector, Function
from .model_versions import ModelVersion
from .submissions import Submission
from .users import User

__all__ = ["Assignment", "ClassificationVerdict", "FeatureVector", "Function", "ModelVersion",
           "Submission", "User"]
