"""Phase 15 - create two isolated Supabase test users and save sign-in
tokens for the curl endpoint tests (needs .env configured).

Uses the admin API with email_confirm=True, so no inbox is needed -
deliberately hackathon-minimal, not a production pattern.

    .venv\\Scripts\\python.exe scripts\\test_auth.py
"""
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import get_client
from supabase import create_client

ROOT = Path(__file__).resolve().parent.parent
SUFFIX = secrets.token_hex(3)


def main() -> None:
    try:
        db = get_client()
    except RuntimeError as exc:
        sys.exit(str(exc))

    tokens = {}
    for name in ("alice", "bob"):
        email = f"{name}.{SUFFIX}@example.com"
        password = f"Passw0rd!{SUFFIX}"
        try:
            db.auth.admin.create_user({"email": email, "password": password,
                                       "email_confirm": True})
            # sign in on a THROWAWAY client: sign_in stores the session on the
            # client, and a signed-in client silently stops acting as admin
            # (later admin calls send the user token -> "User not allowed")
            fresh = create_client(os.environ["SUPABASE_URL"],
                                  os.environ["SUPABASE_SERVICE_KEY"])
            session = fresh.auth.sign_in_with_password({"email": email,
                                                        "password": password})
        except Exception as exc:
            sys.exit(f"creating {name} ({email}) failed: "
                     f"{type(exc).__name__}: {exc}")
        tokens[name] = session.session.access_token
        print(f"{name}: {email} created, token obtained")

    (ROOT / "alice_token.txt").write_text(tokens["alice"])
    (ROOT / "bob_token.txt").write_text(tokens["bob"])
    print("tokens written to alice_token.txt / bob_token.txt")
    print("use as:  curl -H 'Authorization: Bearer <token>' ...")


if __name__ == "__main__":
    main()
