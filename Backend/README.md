# WhoWroteIt Backend

FastAPI + PostgreSQL (Neon) backend for the AI-vs-Human Code Authorship Detector.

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

4.Never commit `.env`.

5. Run the server:
```
   python -m uvicorn app.main:app --reload
```

6. Check it works:
   - http://127.0.0.1:8000/docs
   - http://127.0.0.1:8000/health should return `{"status":"ok","database":"connected"}`

## Notes

- Use Python 3.11 to 3.13 if possible.
- Run all commands from the `Backend/` folder.
- ML packages live in the root `ml-requirements.txt` and are only needed for the classifier tasks.


## Project structure

```
Backend/
├── app/
│   ├── __init__.py
│   ├── main.py       # FastAPI app and /health endpoint
│   ├── config.py     # reads settings from .env
│   └── database.py   # database connection
├── tests/
├── requirements.txt
├── .env.example
└── README.md
```