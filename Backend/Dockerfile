# WhoWroteIt API. Build from the repository root (the image also needs ML/ and WhoWroteIt_ML_New/):
#   docker compose build api        or        docker build -f Backend/Dockerfile .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

# Same layout as the repository, so app/ml_bridge.py finds ML/ and WhoWroteIt_ML_New/ next to Backend/
WORKDIR /app/Backend

# Dependencies first: this slow layer is rebuilt only when requirements.txt changes
COPY Backend/requirements.txt ./
RUN pip install -r requirements.txt

# Analysis code and the one model file the API uses (not the training data or reports)
COPY ML/ /app/ML/
COPY WhoWroteIt_ML_New/src/ /app/WhoWroteIt_ML_New/src/
COPY WhoWroteIt_ML_New/models/new_model.joblib /app/WhoWroteIt_ML_New/models/new_model.joblib

COPY Backend/ ./

RUN useradd --create-home --uid 1000 appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# Bring the database to the latest migration, then serve. One worker: background analysis and the rate
# limiter live in this process's memory.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
