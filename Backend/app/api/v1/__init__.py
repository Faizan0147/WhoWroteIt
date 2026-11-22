from fastapi import APIRouter

from . import analytics, assignments, auth, results, submissions

api_router = APIRouter(prefix="/api/v1")
for module in (auth, assignments, submissions, results, analytics):
    api_router.include_router(module.router)
