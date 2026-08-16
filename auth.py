"""Phase 15 - Supabase Auth wiring (with a testing bypass).

Normal mode: 'Authorization: Bearer <supabase-jwt>' is verified against
Supabase Auth and becomes the caller's user_id.

Testing bypass: with DEV_AUTH_BYPASS=1 in the environment, every request is
treated as the shared demo user and no token is checked at all - auth is
fully disabled for local testing/demo runs. Remove the flag (or set 0) to
restore real verification; nothing else changes.
"""
import os
from pathlib import Path

from fastapi import Header, HTTPException

from db import get_client  # noqa: F401 - importing db also loads .env

ENV_FILE = Path(__file__).resolve().parent / ".env"

DEV_BYPASS = os.environ.get("DEV_AUTH_BYPASS") == "1"
# demo@speechcoach.app (created via admin API, email confirmed)
DEMO_USER_ID = "6375ae25-01b3-485e-9db2-3159034fb85d"


def require_user(authorization: str | None = Header(default=None)) -> str:
    """'Authorization: Bearer <token>' -> verified Supabase user id (text).

    Raises 401 with a clear message on missing / malformed / invalid /
    expired tokens. Skipped entirely while DEV_AUTH_BYPASS=1."""
    if DEV_BYPASS:
        return DEMO_USER_ID

    if not authorization:
        raise HTTPException(401, "missing Authorization header "
                                 "(expected 'Authorization: Bearer <token>')")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "malformed Authorization header "
                                 "(expected 'Authorization: Bearer <token>')")
    try:
        resp = get_client().auth.get_user(token.strip())
    except Exception as exc:
        raise HTTPException(401, f"invalid or expired token: {exc}")
    user = getattr(resp, "user", None)
    if user is None or not getattr(user, "id", None):
        raise HTTPException(401, "invalid or expired token: token has no user")
    return str(user.id)
