"""SQLAlchemy models. Importing this package registers every table on Base.metadata (used by Alembic)."""
from .assignments import Assignment
from .functions import ClassificationVerdict, FeatureVector, Function
from .model_versions import ModelVersion
from .review import ReviewAction
from .similarity import SimilarityMatchedFunction, SimilarityResult
from .submissions import Submission
from .system_config import CONFIG_RANGES, SystemConfig
from .training_data import TrainingDataRecord
from .users import User

__all__ = ["CONFIG_RANGES", "Assignment", "ClassificationVerdict", "FeatureVector", "Function",
           "ModelVersion", "ReviewAction", "SimilarityMatchedFunction", "SimilarityResult", "Submission",
           "SystemConfig", "TrainingDataRecord", "User"]
