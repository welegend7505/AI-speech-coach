"""Phase 7 - Pronunciation Module (lightweight MVP).

CMU dict syllable + stress breakdown, Piper TTS reference audio, and a
Whisper re-transcription match check (correct/retry). Phoneme-level
scoring (wav2vec2) is the stretch goal and intentionally NOT here.

Exposes word_breakdown / generate_reference / check_pronunciation for the
Phase 9 pipeline; run directly for the standalone test:

    .venv\\Scripts\\python.exe scripts\\phase7_pronunciation.py
"""
import re
import subprocess
import sys
from pathlib import Path

import pronouncing
import soundfile as sf

from phase1_stt import transcribe

ROOT = Path(__file__).resolve().parent.parent
PIPER_EXE = ROOT / ".venv" / "Scripts" / "piper.exe"
VOICE = ROOT / "models" / "piper" / "en_US-lessac-medium.onnx"
REF_DIR = ROOT / "output" / "pronunciation"

VOWELS = set("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split())


def word_breakdown(word: str) -> dict | None:
    """CMU phones -> syllable groups, count, stress pattern. None if unknown."""
    entries = pronouncing.phones_for_word(word.lower())
    if not entries:
        return None
    phones = entries[0].split()

    syllables: list[list[str]] = []   # each: [onset..., vowel, coda...]
    buffer: list[str] = []            # consonants waiting for the next vowel
    for p in phones:
        if p.rstrip("012") in VOWELS:
            if not syllables:                      # first vowel
                syllables.append(buffer + [p])
            elif len(buffer) >= 2:                 # VCCV: one consonant stays coda
                syllables[-1] += buffer[:-1]
                syllables.append([buffer[-1], p])
            elif len(buffer) == 1:                 # VCV: consonant goes forward
                syllables.append([buffer[0], p])
            else:                                  # vowel-vowel hiatus
                syllables.append([p])
            buffer = []
        else:
            buffer.append(p)
    if syllables:
        syllables[-1] += buffer                    # trailing consonants -> coda

    stress_pattern = "".join(p[-1] for p in phones if p[-1] in "012")
    primary = stress_pattern.find("1") + 1
    secondary = stress_pattern.find("2") + 1
    return {
        "word": word.lower(),
        "phones": entries[0],
        "syllable_groups": [" ".join(s) for s in syllables],
        "syllable_count": len(syllables),
        "stress_pattern": stress_pattern,
        "primary_stress_syllable": primary if primary else None,
        "secondary_stress_syllable": secondary if secondary else None,
    }


def _safe_stem(word: str) -> str:
    """Filename-safe form of a practice word (blocks path separators etc.)."""
    stem = re.sub(r"[^a-z0-9'-]+", "_", word.lower()).strip("_")
    if not stem:
        raise ValueError(f"{word!r} contains no usable characters")
    return stem


def generate_reference(word: str, length_scale: float = 1.0) -> Path:
    """Speak the word with Piper -> output/pronunciation/<safe-stem>.wav

    length_scale > 1.0 stretches phoneme duration (slower, clearer speech);
    used by the Phase 7B escalating feedback. Slow variant gets a _slow suffix."""
    REF_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "" if length_scale == 1.0 else "_slow"
    out = REF_DIR / f"{_safe_stem(word)}{suffix}.wav"
    cmd = [str(PIPER_EXE), "--model", str(VOICE), "--output_file", str(out)]
    if length_scale != 1.0:
        cmd += ["--length_scale", str(length_scale)]
    subprocess.run(cmd, input=word, text=True, capture_output=True, check=True)
    return out


def check_pronunciation(target: str, recording_path: str | Path) -> dict:
    """Re-transcribe the user's attempt; exact (normalized) match wins."""
    stt = transcribe(recording_path)
    heard = [w["word"].strip().strip(".,!?\"'").lower() for w in stt["words"]]
    ok = target.lower() in heard
    heard_text = " ".join(heard) or stt["text"].strip() or "(nothing recognized)"
    return {"target": target.lower(), "heard": heard_text,
            "verdict": "correct" if ok else "retry"}


def sanity_checks(breakdowns: dict[str, dict | None], ref: Path,
                  checks: list[dict]) -> list[str]:
    problems = []
    for word, b in breakdowns.items():
        if b is None:
            continue
        if not 1 <= b["syllable_count"] <= 8:
            problems.append(f"{word}: syllable count {b['syllable_count']} implausible")
        if b["primary_stress_syllable"] is not None and \
                not 1 <= b["primary_stress_syllable"] <= b["syllable_count"]:
            problems.append(f"{word}: stress position out of range")
    if not ref.exists() or ref.stat().st_size < 1000:
        problems.append(f"reference audio {ref} missing or tiny")
    else:
        data, sr = sf.read(str(ref))
        if not 0.15 <= len(data) / sr <= 3.0:
            problems.append(f"reference audio duration {len(data)/sr:.2f}s implausible")
    for c in checks:
        if c["verdict"] not in ("correct", "retry"):
            problems.append(f"bad verdict: {c}")
    return problems


if __name__ == "__main__":
    # --- 1. breakdowns (incl. one word missing from CMU on purpose) ------
    test_words = ["hello", "pronunciation", "world", "chandigarh", "gujar"]
    breakdowns = {}
    print("WORD BREAKDOWNS:")
    for w in test_words:
        b = word_breakdown(w)
        breakdowns[w] = b
        if b is None:
            print(f"  {w:<15} NOT IN CMU DICT (graceful miss - practice word must be in dict)")
        else:
            print(f"  {w:<15} {b['syllable_count']} syllables, stress pattern {b['stress_pattern']}"
                  f" (primary on syllable {b['primary_stress_syllable']})")
            print(f"  {'':<15} {' | '.join(b['syllable_groups'])}")

    # --- 2. Piper reference audio -----------------------------------------
    ref = generate_reference("hello")
    data, sr = sf.read(str(ref))
    print(f"\nREFERENCE AUDIO: {ref.name} ({len(data)/sr:.2f}s, {ref.stat().st_size} bytes)")

    # --- 3. retry check: round-trip + mismatch ----------------------------
    ok_check = check_pronunciation("hello", ref)
    print(f"\nMATCH CHECK 1: target='hello' vs piper 'hello' audio -> {ok_check['verdict']}"
          f" (heard: {ok_check['heard']!r})")
    bad_check = check_pronunciation("world", ref)
    print(f"MATCH CHECK 2: target='world'  vs piper 'hello' audio -> {bad_check['verdict']}"
          f" (heard: {bad_check['heard']!r})")

    if ok_check["verdict"] != "correct" or bad_check["verdict"] != "retry":
        print("\nSANITY PROBLEM: round-trip should be 'correct' and mismatch 'retry'")
        sys.exit(1)

    problems = sanity_checks(breakdowns, ref, [ok_check, bad_check])
    if problems:
        print("\nSANITY PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nSANITY CHECKS PASSED: breakdowns valid, reference audio generated, "
          "round-trip=correct, mismatch=retry")
