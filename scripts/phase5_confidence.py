"""Phase 5 - Confidence Score.

Combines Phase 2 (pace), Phase 3 (fillers), Phase 4 (audio) into one
0-100 confidence score using CONTEXT.md's draft weights:
    30% pace consistency + 30% pitch variance + 20% pause quality
    + 20% filler density
All mappings are linear and defined as constants below for easy tuning.

Exposes confidence_score() for the Phase 9 pipeline; run directly to test
on both samples:

    .venv\\Scripts\\python.exe scripts\\phase5_confidence.py
"""
import sys
from pathlib import Path

from phase1_stt import transcribe
from phase2_pace import analyze_pace, IDEAL_LOW, IDEAL_HIGH
from phase3_fillers import analyze_fillers
from phase4_audio import analyze_audio

WEIGHTS = {"pace": 0.30, "pitch": 0.30, "pauses": 0.20, "fillers": 0.20}

# --- subscore mappings (all linear, 0-100) ---------------------------------
PACE_DEV_FOR_ZERO = 80.0     # avg wpm away from ideal band that scores 0
PITCH_CV_FULL = 0.25         # pitch CV that scores 100
DEAD_AIR_MIN_S = 5.0         # pauses longer than this are "dead air"
DEAD_AIR_PENALTY = 200.0     # score points lost per unit dead-air fraction
RUSH_RATE_MIN = 1.0          # fewer pauses/min than this = rushed
RUSH_PENALTY = 30.0
FIDGET_RATE_MAX = 10.0       # more pauses/min than this = fidgety
FIDGET_PENALTY_PER = 5.0
FILLER_RATE_FOR_ZERO = 1.5   # fillers per 10 words that scores 0


def subscore_pace(pace: dict) -> float:
    """Word-weighted mean distance of sentence WPMs from the ideal band."""
    total_dev, total_w = 0.0, 0
    for s in pace["sentences"]:
        w = s["wpm"]
        dev = max(0.0, IDEAL_LOW - w) if w < IDEAL_LOW else max(0.0, w - IDEAL_HIGH)
        total_dev += dev * s["word_count"]
        total_w += s["word_count"]
    if total_w == 0:
        return 0.0
    avg_dev = total_dev / total_w
    return round(float(max(0.0, 100 * (1 - avg_dev / PACE_DEV_FOR_ZERO))), 1)


def subscore_pitch(audio: dict) -> float:
    """Pitch CV (std/mean of voiced f0) against the 'fully expressive' cap."""
    return round(min(100.0, 100 * audio["pitch_variance"] / PITCH_CV_FULL), 1)


def subscore_pauses(audio: dict) -> float:
    """Penalize dead air (>5s), rushed (no pauses) and fidgety (too many)."""
    span_min = (audio["duration_s"] - audio["lead_silence_s"]
                - audio["tail_silence_s"]) / 60
    if span_min <= 0:
        return 0.0
    normal = [p for p in audio["pauses"] if p["duration_s"] < DEAD_AIR_MIN_S]
    dead_air = sum(p["duration_s"] for p in audio["pauses"]) - \
        sum(p["duration_s"] for p in normal)
    rate = len(normal) / span_min

    score = 100.0
    score -= (dead_air / (span_min * 60)) * DEAD_AIR_PENALTY
    if rate < RUSH_RATE_MIN:
        score -= (RUSH_RATE_MIN - rate) * RUSH_PENALTY
    if rate > FIDGET_RATE_MAX:
        score -= (rate - FIDGET_RATE_MAX) * FIDGET_PENALTY_PER
    return round(float(max(0.0, min(100.0, score))), 1)


def subscore_fillers(fillers: dict) -> float:
    """Fillers per 10 words against the zero-score density."""
    rate = fillers["filler_count"] / max(fillers["word_count"], 1) * 10
    return round(max(0.0, 100 * (1 - rate / FILLER_RATE_FOR_ZERO)), 1)


def confidence_score(pace: dict, fillers: dict, audio: dict) -> dict:
    components = {
        "pace": subscore_pace(pace),
        "pitch": subscore_pitch(audio),
        "pauses": subscore_pauses(audio),
        "fillers": subscore_fillers(fillers),
    }
    score = round(sum(components[k] * WEIGHTS[k] for k in WEIGHTS), 1)
    return {"confidence_score": score, "components": components,
            "weights": WEIGHTS}


def sanity_checks(cs: dict) -> list[str]:
    problems = []
    for name, val in cs["components"].items():
        if not 0 <= val <= 100:
            problems.append(f"subscore {name}={val} outside [0,100]")
    recomputed = round(sum(cs["components"][k] * cs["weights"][k]
                           for k in cs["weights"]), 1)
    if abs(recomputed - cs["confidence_score"]) > 0.05:
        problems.append(f"score {cs['confidence_score']} != weighted sum {recomputed}")
    if not 0 <= cs["confidence_score"] <= 100:
        problems.append(f"final score outside [0,100]")
    return problems


def _run_on(audio_path: Path) -> None:
    stt = transcribe(audio_path)
    pace = analyze_pace(stt["words"])
    fillers = analyze_fillers(stt["words"], audio_path)
    audio = analyze_audio(audio_path)
    cs = confidence_score(pace, fillers, audio)

    print(f"\n=== {audio_path.name} ===")
    print(f"  pace    {cs['components']['pace']:5.1f}  x {WEIGHTS['pace']}"
          f"  (overall wpm {pace['wpm_overall']}, articulation {pace['wpm_articulation']})")
    print(f"  pitch   {cs['components']['pitch']:5.1f}  x {WEIGHTS['pitch']}"
          f"  (CV {audio['pitch_variance']})")
    print(f"  pauses  {cs['components']['pauses']:5.1f}  x {WEIGHTS['pauses']}"
          f"  ({audio['pause_count']} pauses, {audio['total_pause_s']}s)")
    print(f"  fillers {cs['components']['fillers']:5.1f}  x {WEIGHTS['fillers']}"
          f"  ({fillers['filler_count']} detected)")
    print(f"  CONFIDENCE SCORE: {cs['confidence_score']} / 100")

    problems = sanity_checks(cs)
    if problems:
        print("  SANITY PROBLEMS:")
        for p in problems:
            print(f"    - {p}")
        sys.exit(1)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    _run_on(root / "test_sample.wav")
    _run_on(root / "test_sample_2.wav")
    print("\nSANITY CHECKS PASSED: subscores and weighted sums valid on both samples")
