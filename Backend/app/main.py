from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from .database import get_db
from .rate_limit import rate_limit

app = FastAPI(title="WhoWroteIt API", dependencies=[Depends(rate_limit)])

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}

@app.get("/")
def root():
    return {"message": "WhoWroteIt API is running"}