from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from .database import get_db
from .rate_limit import rate_limit
from .api.v1 import api_router
from .core.errors import register_error_handlers
from .core.upload_limit import UploadSizeLimit
from .analysis import jobs

API_DESCRIPTION = """
Decision support for detecting AI-generated Python code. The system never makes the final decision.

* **Auth:** `POST /api/v1/auth/login` returns a JWT. Send it as `Authorization: Bearer <token>`.
* **Errors:** every error body is `{"error": {"code": "<MACHINE_CODE>", "message": "<text>"}}`.
* **Roles:** Students only upload and see processing state. Instructors see results of their own
  assignments only (404 for anyone else's). Admins read everything but never act on verdicts.
  Admins also manage users, the classifier and thresholds.
* **Rate limit:** 50 requests/min per user (429 `TOO_MANY_REQUESTS` with `Retry-After`).
  Poll `/submissions/{id}/status` at most every 2 seconds.
* Admin, analytics and classifier/config endpoints are added by their owners in the same format.
"""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    jobs.start_background_recovery()  # loads the classifier and finishes analyses a restart interrupted
    yield


app = FastAPI(title="WhoWroteIt API", version="0.1.0", description=API_DESCRIPTION,
              dependencies=[Depends(rate_limit)], lifespan=lifespan)
register_error_handlers(app)
app.add_middleware(UploadSizeLimit)  # refuses oversized uploads before reading them
app.include_router(api_router)

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}

@app.get("/")
def root():
    return {"message": "WhoWroteIt API is running"}
