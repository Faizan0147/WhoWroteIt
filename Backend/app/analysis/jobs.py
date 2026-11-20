"""Runs analyses in the background, inside the API process (no extra services to install).

- After an accepted upload, the route schedules `run_analysis` to run once the 202 response is sent.
- On startup, `start_background_recovery` warms up the classifier and re-runs anything still Pending,
  so a restart in the middle of an analysis loses nothing.
"""
import logging
import threading
from collections.abc import Callable
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis import pipeline
from app.analysis.classifier import Classifier, TrainedClassifier
from app.database import SessionLocal
from app.models import Submission

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _trained_classifier() -> Classifier:
    return TrainedClassifier()


# Replaced in tests
session_factory: Callable[[], Session] = SessionLocal
classifier_factory: Callable[[], Classifier] = _trained_classifier


def run_analysis(submission_id: int) -> None:
    with session_factory() as db:
        try:
            pipeline.analyze(db, submission_id, classifier_factory())
        except Exception as exc:  # noqa: BLE001  never leave a submission Pending because of a bug or a broken model
            db.rollback()
            logger.error("Analysis of submission %s failed: %s", submission_id, type(exc).__name__)
            pipeline.mark_failed(db, submission_id)


def resume_pending() -> int:
    """Analyse every submission still Pending, oldest first. Returns how many were found."""
    with session_factory() as db:
        ids = list(db.scalars(select(Submission.submission_id).where(Submission.status == "Pending")
                             .order_by(Submission.submission_id)))
    for submission_id in ids:
        run_analysis(submission_id)
    return len(ids)


def _recover() -> None:
    try:
        classifier_factory()  # loading the model takes a few seconds; do it before the first upload
        count = resume_pending()
        if count:
            logger.info("Resumed %s pending analyses", count)
    except Exception as exc:  # noqa: BLE001  recovery must not crash the server
        logger.error("Background recovery failed: %s", type(exc).__name__)


def start_background_recovery() -> threading.Thread:
    thread = threading.Thread(target=_recover, name="analysis-recovery", daemon=True)
    thread.start()
    return thread
