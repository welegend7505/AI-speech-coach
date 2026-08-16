"""Phase 10/12/13/14/15 - FastAPI backend.

All data endpoints require 'Authorization: Bearer <supabase-jwt>';
user_id comes from the verified token (Phase 15 auth wiring).

POST /analyze   : multipart audio upload -> CONTEXT.md contract JSON,
                  persisted to Supabase 'sessions'
GET  /health    : liveness probe (no auth)
POST /pronounce : form word (+ optional attempt audio)
                  -> CMU breakdown + Piper reference audio; with attempt audio
                  also correct/retry verdict, persisted to
                  Supabase 'pronunciation_attempts'
GET  /history   : ?limit= -> caller's sessions, newest first,
                  chart fields only (date, wpm, filler_count,
                  confidence_score, grammar_issue_count)
GET  /pronunciation-history : ?limit= -> attempts (word, is_correct, date),
                  newest first
GET  /audio/*   : static serving of output/ (spoken + pronunciation wavs)

Run:  .venv\\Scripts\\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
"""
import sys
import threading
import time
from pathlib import Path

import soundfile as sf
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from auth import require_user
from db import get_client
from phase7b_mastery import PracticeTracker
from phase7_pronunciation import generate_reference, word_breakdown
from pipeline import NoSpeechError, run_pipeline, validate_contract
from to_wav import convert

ALLOWED_SUFFIXES = {".wav", ".m4a", ".mp3", ".webm", ".ogg", ".flac"}
UPLOADS = ROOT / "uploads"

app = FastAPI(title="AI Speech Coach")

# Next.js dev server will call this API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# Single-flight guard: /analyze is CPU-heavy (whisper + librosa + ollama on a
# laptop). Concurrent requests stack into minutes-long queues and every caller
# just sees a spinner. One at a time, with a clear 429 instead.
_ANALYZE_LOCK = threading.Lock()


def _prune_spoken(keep: int = 20) -> None:
    """Keep only the newest `keep` spoken-feedback wavs (each request writes one)."""
    spoken = ROOT / "output" / "spoken"
    wavs = sorted(spoken.glob("*.wav"), key=lambda p: p.stat().st_mtime,
                  reverse=True)
    for stale in wavs[keep:]:
        stale.unlink(missing_ok=True)


def _save_upload(file: UploadFile, suffix: str) -> Path:
    """Persist an upload, decode to wav, validate it is real audio.

    Raises HTTPException 415 (bad type) or 400 (empty/undecodable);
    never leaves temp files behind on failure."""
    UPLOADS.mkdir(exist_ok=True)
    stem = f"upload_{time.time_ns()}"
    src = UPLOADS / f"{stem}{suffix}"
    src.write_bytes(file.file.read())
    wav = src
    try:
        if suffix != ".wav":
            wav = UPLOADS / f"{stem}.wav"
            try:
                convert(src, wav)
            except Exception as exc:
                raise HTTPException(400, f"could not decode audio: {exc}")
        try:
            info = sf.info(str(wav))
            if info.frames <= 0:
                raise sf.LibsndfileError("zero frames")
        except Exception as exc:
            raise HTTPException(400, f"audio file is empty or unreadable: {exc}")
    except BaseException:
        for p in UPLOADS.glob(f"{stem}*"):
            p.unlink(missing_ok=True)
        raise
    return wav


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


SESSION_FIELDS = ("transcript", "wpm", "filler_count", "filler_breakdown",
                  "grammar_issues", "confidence_score", "pitch_variance",
                  "pause_count", "ai_feedback")

# Phase 7B practice-until-mastery loop state, per (user, word).
# In-memory: resets on server restart - acceptable until Supabase-backed
# state arrives; attempt history itself is persisted per attempt below.
TRACKER = PracticeTracker()


def _insert_row(table: str, row: dict, label: str) -> bool:
    """Insert one row into a Supabase table.

    Pure side effect: never breaks an endpoint response. Returns False with a
    terminal WARNING on failure (the live result is worth more than history)."""
    try:
        get_client().table(table).insert(row).execute()
        return True
    except Exception as exc:
        print(f"[{label}] WARNING row NOT saved to Supabase '{table}': {exc}",
              file=sys.stderr, flush=True)
        return False


def _save_session(contract: dict, user_id: str) -> bool:
    """Persist the analysis contract to Supabase 'sessions'."""
    row = {k: contract[k] for k in SESSION_FIELDS}
    row["user_id"] = user_id
    return _insert_row("sessions", row, "analyze")


@app.post("/analyze")
def analyze(file: UploadFile = File(...),
            user_id: str = Depends(require_user)) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, f"unsupported type {suffix!r}; "
                                 f"allowed: {sorted(ALLOWED_SUFFIXES)}")

    started = time.time()
    if not _ANALYZE_LOCK.acquire(blocking=False):
        raise HTTPException(429, "Your coach is still analyzing the previous "
                                 "recording - give it a moment, then try again.")
    wav = _save_upload(file, suffix)
    try:
        try:
            contract, diag = run_pipeline(wav)
        except NoSpeechError as exc:
            raise HTTPException(422, str(exc))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(500, f"pipeline failed: {exc}")

        problems = validate_contract(contract)
        if problems:
            raise HTTPException(500, f"contract violation: {problems}")

        saved = _save_session(contract, user_id)

        print(f"[analyze] {wav.name} -> confidence {contract['confidence_score']} "
              f"| wpm {contract['wpm']} | fillers {contract['filler_count']} "
              f"| {round(time.time() - started, 1)}s total "
              f"| timings {diag['timings_s']} | llm_used={diag['llm_used']} "
              f"| saved={saved} user_id={user_id!r}",
              flush=True)
        if contract["feedback_audio"]:
            _prune_spoken()
        return contract
    finally:
        _ANALYZE_LOCK.release()
        # uploaded + converted temp files never survive the request
        for p in UPLOADS.glob(f"{wav.stem}*"):
            p.unlink(missing_ok=True)


@app.post("/pronounce")
def pronounce(word: str = Form(...),
              attempt: UploadFile | None = File(None),
              user_id: str = Depends(require_user)) -> dict:
    """Phase 13: word in -> breakdown + reference audio; with attempt audio,
    also the correct/retry verdict, persisted to pronunciation_attempts."""
    word = word.strip()
    if not word or len(word.split()) != 1 or len(word) > 40:
        raise HTTPException(422, "provide a single practice word (max 40 chars)")

    breakdown = word_breakdown(word)
    reference_audio = None
    try:
        reference_audio = generate_reference(word).relative_to(ROOT).as_posix()
    except Exception as exc:
        print(f"[pronounce] reference audio failed: {exc}", file=sys.stderr,
              flush=True)

    # Without attempt audio: breakdown + reference only, nothing to save.
    if attempt is None:
        print(f"[pronounce] {word!r} -> in_cmu={breakdown is not None} "
              f"ref={reference_audio} (no attempt)", flush=True)
        return {"word": word.lower(), "in_cmu": breakdown is not None,
                "breakdown": breakdown, "reference_audio": reference_audio,
                "attempt": None, "loop": None, "saved": None}

    suffix = Path(attempt.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, f"unsupported type {suffix!r}; "
                                 f"allowed: {sorted(ALLOWED_SUFFIXES)}")
    wav = _save_upload(attempt, suffix)
    try:
        try:
            # Phase 7B loop: same Whisper match check plus mastery tracking
            # and escalating feedback (message/audio_to_play/syllable_hint)
            loop = TRACKER.submit(user_id, word, wav)
        except Exception as exc:
            raise HTTPException(500, f"pronunciation check failed: {exc}")

        # same JSON back whether or not the Supabase insert worked
        saved = _insert_row("pronunciation_attempts",
                            {"user_id": user_id, "word": word.lower(),
                             "is_correct": loop["is_correct"],
                             "attempt_audio_url": None},
                            "pronounce")
        print(f"[pronounce] {word!r} -> attempt {loop['attempt_number']} "
              f"correct={loop['is_correct']} streak={loop['consecutive_correct_count']} "
              f"mastered={loop['is_mastered']} saved={saved}", flush=True)
        return {"word": word.lower(), "in_cmu": breakdown is not None,
                "breakdown": breakdown, "reference_audio": reference_audio,
                "attempt": {"is_correct": loop["is_correct"],
                            "verdict": loop["is_correct"] and "correct" or "retry",
                            "heard": loop["heard"]},
                "loop": {"attempt_number": loop["attempt_number"],
                         "consecutive_correct_count": loop["consecutive_correct_count"],
                         "is_mastered": loop["is_mastered"],
                         "message": loop["message"],
                         "audio_to_play": loop["audio_to_play"],
                         "syllable_hint": loop["syllable_hint"]},
                "saved": saved}
    finally:
        for p in UPLOADS.glob(f"{wav.stem}*"):
            p.unlink(missing_ok=True)


def _session_chart_rows(rows: list[dict]) -> list[dict]:
    """Supabase session rows -> the minimal chart fields (pure, testable).

    grammar_issue_count is derived here so the jsonb blob never crosses the
    wire to the frontend."""
    return [{"date": r["created_at"],
             "wpm": r["wpm"],
             "filler_count": r["filler_count"],
             "confidence_score": r["confidence_score"],
             "grammar_issue_count": len(r["grammar_issues"] or [])}
            for r in rows]


@app.get("/history")
def history(user_id: str = Depends(require_user), limit: int = 50) -> dict:
    """Phase 14: a user's past sessions, newest first - the growth-chart feed."""
    try:
        rows = (get_client().table("sessions")
                .select("created_at, wpm, filler_count, confidence_score, "
                        "grammar_issues")
                .eq("user_id", user_id)
                .order("created_at", desc=True)
                .limit(limit).execute().data)
    except Exception as exc:
        # history has no offline value to fall back on - be loud, not fake-empty
        raise HTTPException(503, f"history unavailable: {exc}")
    print(f"[history] user_id={user_id!r} -> {len(rows)} sessions", flush=True)
    return {"user_id": user_id, "sessions": _session_chart_rows(rows)}


@app.get("/pronunciation-history")
def pronunciation_history(user_id: str = Depends(require_user),
                          limit: int = 100) -> dict:
    """Phase 14: a user's pronunciation attempts, newest first - the
    mastery-over-time feed."""
    try:
        rows = (get_client().table("pronunciation_attempts")
                .select("created_at, word, is_correct")
                .eq("user_id", user_id)
                .order("created_at", desc=True)
                .limit(limit).execute().data)
    except Exception as exc:
        raise HTTPException(503, f"pronunciation history unavailable: {exc}")
    print(f"[pronunciation-history] user_id={user_id!r} -> "
          f"{len(rows)} attempts", flush=True)
    return {"user_id": user_id,
            "attempts": [{"word": r["word"], "is_correct": r["is_correct"],
                          "date": r["created_at"]} for r in rows]}


# Serve generated wavs (spoken feedback + pronunciation references) so the
# frontend can play them. Mounts must come after route definitions.
for sub in ("spoken", "pronunciation"):
    (ROOT / "output" / sub).mkdir(parents=True, exist_ok=True)
app.mount("/audio", StaticFiles(directory=str(ROOT / "output")), name="audio")
