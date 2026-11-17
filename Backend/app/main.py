from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from .database import get_db
from .rate_limit import rate_limit
from .api.v1 import api_router
from .core.errors import register_error_handlers

API_DESCRIPTION = """
Decision support for detecting AI-generated Python code. The system never makes the final decision.

* **Auth:** `POST /api/v1/auth/login` returns a JWT. Send it as `Authorization: Bearer <token>`.
* **Errors:** every error body is `{"error": {"code": "<MACHINE_CODE>", "message": "<text>"}}`.
* **Roles:** Students only upload and see processing state. Instructors see results of their own
  assignments only (403 otherwise). Admins manage users, the classifier and thresholds.
* **Rate limit:** 50 requests/min per user (429 `TOO_MANY_REQUESTS` with `Retry-After`).
  Poll `/submissions/{id}/status` at most every 2 seconds.
* Admin, analytics and classifier/config endpoints are added by their owners in the same format.
"""

app = FastAPI(title="WhoWroteIt API", version="0.1.0", description=API_DESCRIPTION,
              dependencies=[Depends(rate_limit)])
register_error_handlers(app)
app.include_router(api_router)

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}

@app.get("/")
def root():
    return {"message": "WhoWroteIt API is running"}
