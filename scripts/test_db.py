"""Phase 11 - Supabase connection test (standalone).

Inserts one row into each table, reads it back, verifies the round-trip
(including jsonb fields), then deletes the test rows so the tables stay clean.

    .venv\\Scripts\\python.exe scripts\\test_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import get_client

TEST_USER = "phase11-test-user"


def main() -> None:
    try:
        db = get_client()
    except RuntimeError as exc:
        sys.exit(str(exc))
    print("client created (service role)")

    # --- sessions ---------------------------------------------------------
    session_row = {
        "user_id": TEST_USER,
        "transcript": "This is a Phase 11 connection test transcript.",
        "wpm": 132,
        "filler_count": 2,
        "filler_breakdown": {"um": 1, "like": 1},
        "grammar_issues": [{"message": "test issue", "position": [5, 9]}],
        "confidence_score": 74,
        "pitch_variance": 0.42,
        "pause_count": 3,
        "ai_feedback": "Test feedback paragraph for the connection check.",
    }
    inserted = db.table("sessions").insert(session_row).execute()
    sid = inserted.data[0]["id"]
    print(f"inserted sessions row id={sid}")

    back = db.table("sessions").select("*").eq("id", sid).single().execute().data
    checks = [
        back["user_id"] == TEST_USER,
        back["wpm"] == 132 and back["confidence_score"] == 74,
        back["filler_breakdown"] == {"um": 1, "like": 1},          # jsonb dict
        back["grammar_issues"] == [{"message": "test issue",
                                    "position": [5, 9]}],          # jsonb list
        back["created_at"] is not None,
    ]
    print(f"read back: wpm={back['wpm']} conf={back['confidence_score']} "
          f"breakdown={back['filler_breakdown']} created_at={back['created_at']}")
    assert all(checks), f"sessions round-trip mismatch: {checks}"

    # --- pronunciation_attempts --------------------------------------------
    attempt_row = {
        "user_id": TEST_USER,
        "word": "schedule",
        "is_correct": True,
        "attempt_audio_url": None,
    }
    inserted = db.table("pronunciation_attempts").insert(attempt_row).execute()
    aid = inserted.data[0]["id"]
    back = (db.table("pronunciation_attempts").select("*")
            .eq("id", aid).single().execute().data)
    assert back["word"] == "schedule" and back["is_correct"] is True
    print(f"pronunciation_attempts round-trip ok: word={back['word']} "
          f"is_correct={back['is_correct']} created_at={back['created_at']}")

    # --- cleanup -------------------------------------------------------------
    db.table("sessions").delete().eq("id", sid).execute()
    db.table("pronunciation_attempts").delete().eq("id", aid).execute()
    left = (db.table("sessions").select("id", count="exact")
            .eq("user_id", TEST_USER).execute().count)
    assert left == 0, "test rows not cleaned up"
    print("test rows deleted - tables clean")

    print("\nPHASE 11 CONNECTION TEST PASSED: both tables insert/read/delete fine")


if __name__ == "__main__":
    main()
