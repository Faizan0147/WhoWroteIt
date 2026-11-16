import os

# app.config needs DATABASE_URL at import time. Tests that do not touch the database get a dummy one
# when neither the environment nor Backend/.env provides it.
_ENV_FILE = os.path.join(os.path.dirname(__file__), "..", ".env")
if "DATABASE_URL" not in os.environ and not os.path.exists(_ENV_FILE):
    os.environ["DATABASE_URL"] = "postgresql+psycopg://user:password@localhost:5432/unused"

# Tests always sign tokens with their own throwaway secret, never the developer's real one
os.environ["JWT_SECRET"] = "test-only-secret-not-used-anywhere-else-0123456789"
os.environ["ALLOWED_EMAIL_DOMAINS"] = "neduet.edu.pk"
