"""Shared route dependencies."""
from fastapi import Depends
from fastapi.security import HTTPBearer

# Token sent as `Authorization: Bearer <jwt>`. Real verification arrives with feat/auth-login-register.
bearer_scheme = HTTPBearer(auto_error=False, description="JWT from POST /api/v1/auth/login")

requires_login = [Depends(bearer_scheme)]
