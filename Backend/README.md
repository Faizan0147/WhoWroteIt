# WhoWroteIt Backend

FastAPI + PostgreSQL backend for the AI-vs-Human Code Authorship Detector.
Full setup, including Docker, is in the main `README.md` at the repository root; the steps below are the
short version for running the API on your machine.

## Setup (Windows)

1. Go to the backend folder:
```
   cd Backend
```

2. Create and activate a virtual environment:
```
   python -m venv venv
   venv\Scripts\activate
```
   Your prompt should now start with `(venv)`.

3. Install dependencies:
```
   pip install -r requirements.txt
```

4. Copy `.env.example` to `.env`, set your database URLs and a `JWT_SECRET` (the file shows how to
   generate one). Never commit `.env`.

5. Create the tables (run again whenever new migrations arrive):
```
   alembic upgrade head
```

6. Run the server:
```
   python -m uvicorn app.main:app --reload
```

7. Check it works:
   - http://127.0.0.1:8000/docs
   - http://127.0.0.1:8000/health should return `{"status":"ok","database":"connected"}`

## Notes

- Python 3.11 to 3.14.
- Create the first admin or instructor with `python -m scripts.create_user --role Admin ...`
  (registration only creates students).
- Run all commands from the `Backend/` folder.
- Analysis uses code outside `Backend/`: `ML/` (parsing, features, plagiarism) and `WhoWroteIt_ML_New/`
  (the classifier and its model file). Keep both folders next to `Backend/`; `app/ml_bridge.py` imports them.
- The first analysis after startup waits a few seconds while the classifier loads.

## Database and tests

- The schema is defined only by Alembic migrations in `alembic/versions/` (design: `docs/design/erd.dbml`).
  Never edit a merged migration; add a new one. Keep one linear history (`alembic heads` shows one head).
- `pytest` runs unit tests always, and `ruff check .` the linter. The GitHub Actions workflow runs both (started by hand for now). Integration tests run the migrations against `TEST_DATABASE_URL`
  and are skipped when it is not set. That database is wiped on each run.

## API contract

- Endpoints, request/response schemas and error codes: `docs/api/openapi.json` (or `/docs` while the server runs).
- After changing any endpoint, regenerate it with `python -m scripts.export_openapi` and commit the file;
  `tests/test_api_contract.py` fails if it is out of date.


## Project structure

```
Backend/
├── app/
│   ├── __init__.py
│   ├── main.py       # FastAPI app and /health endpoint
│   ├── config.py     # reads settings from .env
│   ├── database.py   # database connection
│   ├── api/v1/       # routers (thin: validate, call a service, return a schema)
│   ├── core/         # error handling and shared helpers
│   ├── models/       # SQLAlchemy models
│   └── schemas/      # Pydantic request/response models
├── alembic/          # database migrations
├── scripts/          # export_openapi.py, create_user.py
├── Dockerfile        # built by compose.yaml at the repository root
├── tests/            # unit tests; tests/integration/ needs PostgreSQL
├── requirements.txt
├── .env.example
└── README.md
```