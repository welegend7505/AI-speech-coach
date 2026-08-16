"""Phase 7B - Pronunciation Practice-Until-Mastery Loop.

Extends Phase 7's one-shot match check into a retry loop with escalating
feedback and per-word mastery tracking. Scope is strictly pronunciation
accuracy: NO pace/pitch analysis here - that belongs to the full-speech
pipeline only (Phases 2/4/5), per CONTEXT.md's feature scope.

Two layers:
  practice_attempt(word, attempt_number, consecutive_correct, audio)
      Stateless core: caller holds the state, gets updated state back.
  PracticeTracker
      Thin in-memory (user, word) -> state store so the API layer (and
      later Supabase, Phases 11-13) has somewhere to hang the loop on.

Loop rules:
  - correct            -> consecutive_correct += 1; at MASTERY_THRESHOLD the
                          word is mastered and the loop ends with success
  - correct, not yet   -> ask for one more confirming attempt
  - incorrect          -> consecutive_correct resets to 0, loop continues
  - attempt tracking   -> attempt_number counts EVERY attempt for the word
                          (correct or not), so it doubles as the per-word
                          practice total for growth tracking
  - escalation         -> incorrect on attempts 1-2: replay the reference;
                          incorrect on attempts 3+: also point at the likely
                          wrong syllable (heuristic, not phoneme scoring) and
                          hand out a slowed reference + syllable-by-syllable
                          breakdown

Standalone simulated-sequence test:
    .venv\\Scripts\\python.exe scripts\\phase7b_mastery.py
"""
import subprocess
import sys
from pathlib import Path

from phase7_pronunciation import (ROOT, check_pronunciation, generate_reference,
                                  word_breakdown)

MASTERY_THRESHOLD = 2      # consecutive correct attempts that end the loop
DETAILED_FROM_ATTEMPT = 3  # attempt number where feedback escalates
SLOW_LENGTH_SCALE = 1.8    # piper --length_scale for the slowed reference


def _likely_wrong_syllable(target_bd: dict | None,
                           heard_text: str) -> tuple[int | None, str]:
    """Heuristic pointer at the syllable to work on (NOT phoneme scoring).

    Compares the CMU breakdown of what Whisper heard against the target's:
    dropped/extra syllables and stress-position mismatches each point at a
    1-based syllable index. Falls back to the target's stressed syllable."""
    if target_bd is None:
        return None, "word is not in the CMU dictionary - mimic the slowed reference"
    n_target = target_bd["syllable_count"]
    primary = target_bd["primary_stress_syllable"] or 1
    target = target_bd["word"]

    if heard_text.startswith("(nothing"):
        return primary, (f"no clear word came through - aim the emphasis at "
                         f"syllable {primary} of {n_target}")
    heard_words = heard_text.replace("-", " ").split()
    if not heard_words:
        return primary, (f"no clear word came through - aim the emphasis at "
                         f"syllable {primary} of {n_target}")
    heard_bd = word_breakdown(heard_words[0])
    if heard_bd is None:
        return primary, (f"'{heard_words[0]}' is not in the CMU dictionary - "
                         f"aim the emphasis at syllable {primary} of {n_target}")

    n_heard = heard_bd["syllable_count"]
    if n_heard < n_target:
        first_missing = min(n_heard + 1, n_target)
        return first_missing, (f"'{heard_words[0]}' has {n_heard} syllable(s) but "
                               f"'{target}' has {n_target} - you may be dropping "
                               f"syllable {first_missing}")
    if n_heard > n_target:
        return primary, (f"'{heard_words[0]}' has {n_heard} syllables but "
                         f"'{target}' has {n_target} - you may be adding an extra "
                         f"syllable; keep it to {n_target}")
    for i, (t, h) in enumerate(zip(target_bd["stress_pattern"],
                                   heard_bd["stress_pattern"]), 1):
        if t != h:
            return i, (f"stress placement differs at syllable {i} - the "
                       f"emphasis should land there")
    return primary, (f"sounds close but not exact - make the emphasis land "
                     f"clearly on syllable {primary}")


def practice_attempt(word: str, attempt_number: int, consecutive_correct: int,
                     attempt_audio: str | Path) -> dict:
    """One attempt through the mastery loop.

    Takes the caller-held state (attempt_number, consecutive_correct) plus the
    new attempt's audio file; runs the Phase 7 Whisper match check and returns
    the updated state plus stage-appropriate feedback:

        {is_correct, attempt_number, consecutive_correct_count, is_mastered,
         message, audio_to_play, syllable_hint, heard}

    audio_to_play is a server-relative posix path (or None); syllable_hint is
    a 1-based syllable index or None."""
    word = word.strip().lower()
    check = check_pronunciation(word, attempt_audio)
    is_correct = check["verdict"] == "correct"
    bd = word_breakdown(word)

    attempt_number += 1                       # counts every attempt
    consecutive_correct = consecutive_correct + 1 if is_correct else 0
    is_mastered = is_correct and consecutive_correct >= MASTERY_THRESHOLD

    if is_mastered:
        message = (f"Mastered! You pronounced '{word}' correctly "
                   f"{consecutive_correct} times in a row - on to the next word.")
        audio_to_play, syllable_hint = None, None
    elif is_correct:
        message = (f"Correct! Say it once more, exactly the same way, to "
                   f"confirm it sticks ({consecutive_correct} of "
                   f"{MASTERY_THRESHOLD}).")
        audio_to_play, syllable_hint = None, None
    elif attempt_number < DETAILED_FROM_ATTEMPT:
        audio_to_play = (generate_reference(word).relative_to(ROOT).as_posix()
                         if bd else None)
        syllable_hint = None
        message = (f"Not quite - listen to the reference audio and try again "
                   f"(attempt {attempt_number}).")
    else:
        audio_to_play = (generate_reference(word, length_scale=SLOW_LENGTH_SCALE)
                         .relative_to(ROOT).as_posix() if bd else None)
        syllable_hint, hint_reason = _likely_wrong_syllable(bd, check["heard"])
        syllables = " - ".join(bd["syllable_groups"]) if bd else ""
        hint = f" Likely problem: {hint_reason}." if hint_reason else ""
        message = (f"Still not there (attempt {attempt_number}).{hint} Slow it "
                   f"right down and say it one syllable at a time: {syllables}. "
                   f"Use the slowed reference audio as your model.")

    return {
        "is_correct": is_correct,
        "attempt_number": attempt_number,
        "consecutive_correct_count": consecutive_correct,
        "is_mastered": is_mastered,
        "message": message,
        "audio_to_play": audio_to_play,
        "syllable_hint": syllable_hint,
        "heard": check["heard"],
    }


class PracticeTracker:
    """In-memory (user, word) -> attempt state. Supabase replaces this in a
    later phase; keeping it as one small class makes that swap trivial."""

    def __init__(self) -> None:
        self._state: dict[tuple[str, str], dict] = {}

    def submit(self, user: str, word: str, attempt_audio: str | Path) -> dict:
        key = (user, word.strip().lower())
        st = self._state.get(key, {"attempt_number": 0, "consecutive_correct": 0})
        result = practice_attempt(word, st["attempt_number"],
                                  st["consecutive_correct"], attempt_audio)
        if result["is_mastered"]:
            self._state.pop(key, None)   # loop ended; fresh state on revisit
        else:
            self._state[key] = {"attempt_number": result["attempt_number"],
                                "consecutive_correct":
                                    result["consecutive_correct_count"]}
        return result


# --- simulated-sequence test -------------------------------------------------
def _ensure_attempt_audio() -> tuple[Path, Path]:
    """(incorrect-attempt wav, correct-attempt wav) for the word 'schedule'."""
    piper = ROOT / ".venv" / "Scripts" / "piper.exe"
    voice = ROOT / "models" / "piper" / "en_US-lessac-medium.onnx"
    wrong, right = ROOT / "attempt_wrong.wav", ROOT / "attempt_schedule.wav"
    for path, text in ((wrong, "Banana."), (right, "Schedule.")):
        if not path.exists():
            subprocess.run([str(piper), "--model", str(voice),
                            "--output_file", str(path)],
                           input=text, text=True, capture_output=True, check=True)
    return wrong, right


def _show(step: str, r: dict) -> None:
    print(f"\n--- {step}")
    print(f"    correct={r['is_correct']}  attempt={r['attempt_number']}  "
          f"consecutive={r['consecutive_correct_count']}  "
          f"mastered={r['is_mastered']}  heard={r['heard']!r}")
    print(f"    audio_to_play={r['audio_to_play']}  syllable_hint={r['syllable_hint']}")
    print(f"    MESSAGE: {r['message']}")


if __name__ == "__main__":
    wrong, right = _ensure_attempt_audio()
    print(f"test audio: WRONG attempt = {wrong.name} ('Banana'), "
          f"CORRECT attempt = {right.name} ('Schedule'), target word = 'schedule'")
    failures = []

    # --- sequence A: wrong, wrong, wrong, correct, correct ------------------
    print("\n" + "=" * 70)
    print("SEQUENCE A (via PracticeTracker): 3 incorrect, then 2 correct")
    tracker = PracticeTracker()
    results = []
    for i, audio in enumerate([wrong, wrong, wrong, right, right], 1):
        results.append(tracker.submit("demo", "schedule", audio))
        _show(f"attempt {i} ({'WRONG' if audio is wrong else 'CORRECT'} audio)",
              results[-1])

    r3, r4, r5 = results[2], results[3], results[4]
    if not (r3["syllable_hint"] and r3["audio_to_play"].endswith("_slow.wav")):
        failures.append("attempt 3 must escalate (syllable hint + slowed audio)")
    if results[1]["syllable_hint"] is not None:
        failures.append("attempt 2 must NOT escalate yet")
    if not r4["is_correct"] and r4["is_mastered"]:
        failures.append("single correct after streak must not master")
    if not (r5["is_mastered"] and r5["consecutive_correct_count"] == 2):
        failures.append("mastery must trigger exactly on 2nd consecutive correct")

    # --- sequence B: correct, wrong, correct, correct ------------------------
    print("\n" + "=" * 70)
    print("SEQUENCE B (via pure practice_attempt): correct, wrong, correct, correct")
    an, cc = 0, 0
    seq = []
    for i, audio in enumerate([right, wrong, right, right], 1):
        r = practice_attempt("schedule", an, cc, audio)
        an, cc = r["attempt_number"], r["consecutive_correct_count"]
        seq.append(r)
        _show(f"attempt {i} ({'WRONG' if audio is wrong else 'CORRECT'} audio)", r)

    if seq[0]["is_mastered"] or seq[0]["consecutive_correct_count"] != 1:
        failures.append("first correct alone must not master")
    if seq[1]["consecutive_correct_count"] != 0:
        failures.append("incorrect must reset consecutive count to 0")
    if seq[2]["is_mastered"]:
        failures.append("correct-wrong-correct must not master (needs 2 in a row)")
    if not seq[3]["is_mastered"]:
        failures.append("correct-wrong-correct-correct must master at the end")

    print("\n" + "=" * 70)
    if failures:
        print("SEQUENCE CHECKS FAILED:")
        for f in failures:
            print(f"  - {f}")
        sys.exit(1)
    print("ALL SEQUENCE CHECKS PASSED: escalation at attempt 3, mastery only "
          "after 2 consecutive correct, reset works, no false mastery")
