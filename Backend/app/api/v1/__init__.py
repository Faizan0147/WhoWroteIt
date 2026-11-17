from fastapi import APIRouter

from . import assignments, auth, results, submissions

api_router = APIRouter(prefix="/api/v1")
for module in (auth, assignments, submissions, results):
    api_router.include_router(module.router)
