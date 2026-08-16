"""Phase 11 - Supabase client for the FastAPI backend.

Loads secrets from .env (tiny stdlib loader - no extra dependency) and hands
out a Client built on the service_role key, which bypasses Row Level
Security. That is correct for the trusted backend; the frontend will use the
anon key + auth instead (Phase 12/13).

get_client() raises RuntimeError (not sys.exit) when unconfigured, so request
handlers can catch it and degrade gracefully instead of killing the worker.
"""
import os
from pathlib import Path

from supabase import create_client

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"


def load_env(path: Path = ENV_FILE) -> None:
    """Populate os.environ from KEY=VALUE lines; never overrides real env vars."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


load_env()

_CLIENT = None  # cached: create_client builds an httpx client; reuse it


def get_client():
    """Cached Supabase Client (service role).

    Raises RuntimeError with actionable text when SUPABASE_URL /
    SUPABASE_SERVICE_KEY are missing - callers decide how to degrade."""
    global _CLIENT
    if _CLIENT is None:
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_SERVICE_KEY")
        missing = [n for n, v in (("SUPABASE_URL", url),
                                  ("SUPABASE_SERVICE_KEY", key)) if not v]
        if missing:
            raise RuntimeError(
                f"missing {missing} in environment or {ENV_FILE} - "
                f"copy .env.example to .env and fill it in")
        _CLIENT = create_client(url, key)
    return _CLIENT
