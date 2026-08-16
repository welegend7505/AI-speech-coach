"""Phase 2 - Pace Analysis.

Builds on Phase 1 word timestamps: overall WPM, per-sentence WPM, and
rushing/ideal/dragging flags. Exposes analyze_pace() for the Phase 9
pipeline; run directly for the standalone test:

    .venv\\Scripts\\python.exe scripts\\phase2_pace.py [audio.wav]
"""
import sys
from pathlib import Path

from phase1_stt import transcribe

GAP_SPLIT_S = 1.5        # pause (s) that ends a sentence even without punctuation
IDEAL_LOW, IDEAL_HIGH = 120, 150
RUSH_ABOVE = 160
DRAG_BELOW = 100


def flag_pace(wpm: float) -> str:
    if wpm > RUSH_ABOVE:
        return "rushing"
    if wpm > IDEAL_HIGH:
        return "slightly_fast"    # 150-160: user-spec dead zone, kept informative
    if wpm >= IDEAL_LOW:
        return "ideal"            # 120-150 inclusive (CONTEXT.md ideal band)
    if wpm >= DRAG_BELOW:
        return "slightly_slow"    # 100-120: user-spec dead zone, kept informative
    return "dragging"


def split_sentences(words: list[dict], gap_threshold: float = GAP_SPLIT_S) -> list[list[dict]]:
    """Split word stream into sentences on terminal punctuation or a long gap."""
    sentences, current = [], []
    for w in words:
        if current:
            prev = current[-1]
            terminal = prev["word"].endswith((".", "!", "?"))
            long_gap = w["start"] - prev["end"] > gap_threshold
            if terminal or long_gap:
                sentences.append(current)
                current = []
        current.append(w)
    if current:
        sentences.append(current)
    return sentences


def analyze_pace(words: list[dict]) -> dict:
    """words = Phase 1 word list -> overall + per-sentence pace metrics."""
    if not words:
        return {"wpm_overall": 0.0, "wpm_articulation": 0.0,
                "speech_time_s": 0.0, "sentences": []}

    total_span = words[-1]["end"] - words[0]["start"]

    sentences = []
    for ws in split_sentences(words):
        span = ws[-1]["end"] - ws[0]["start"]
        wpm = round(len(ws) / span * 60, 1) if span > 0 else 0.0
        sentences.append({
            "text": " ".join(w["word"] for w in ws),
            "start": ws[0]["start"],
            "end": ws[-1]["end"],
            "word_count": len(ws),
            "wpm": wpm,
            "flag": flag_pace(wpm),
        })

    articulation_time = sum(s["end"] - s["start"] for s in sentences)
    return {
        "wpm_overall": round(len(words) / total_span * 60, 1),        # pauses included
        "wpm_articulation": round(len(words) / articulation_time * 60, 1),  # pauses excluded
        "speech_time_s": round(total_span, 2),
        "sentences": sentences,
    }


def sanity_checks(pace: dict, n_words: int) -> list[str]:
    problems = []
    if sum(s["word_count"] for s in pace["sentences"]) != n_words:
        problems.append("sentence word counts don't sum to total word count")
    starts = [s["start"] for s in pace["sentences"]]
    if starts != sorted(starts):
        problems.append("sentence start times not monotonic")
    if not 20 <= pace["wpm_overall"] <= 300:
        problems.append(f"overall WPM {pace['wpm_overall']} outside plausible human range")
    if not pace["wpm_articulation"] >= pace["wpm_overall"]:
        problems.append("articulation WPM should be >= overall WPM (pauses excluded)")
    for s in pace["sentences"]:
        if not 0 < s["wpm"] <= 400:
            problems.append(f"sentence wpm={s['wpm']} implausible: {s['text'][:40]!r}")
    return problems


if __name__ == "__main__":
    default_audio = Path(__file__).resolve().parent.parent / "test_sample.wav"
    audio = Path(sys.argv[1]) if len(sys.argv) > 1 else default_audio

    result = transcribe(audio)
    words = result["words"]
    pace = analyze_pace(words)

    print(f"words={len(words)} | speech span {pace['speech_time_s']}s "
          f"| transcribe {result['timings']['transcribe_s']}s")
    print(f"\nOVERALL WPM (pauses included): {pace['wpm_overall']}")
    print(f"articulation WPM (pauses excluded): {pace['wpm_articulation']}")

    print(f"\nPER-SENTENCE PACE ({len(pace['sentences'])} sentences):")
    for i, s in enumerate(pace["sentences"], 1):
        text = s["text"] if len(s["text"]) <= 58 else s["text"][:55] + "..."
        print(f"  {i}. [{s['start']:5.1f}-{s['end']:5.1f}s] {s['word_count']:2d}w "
              f"{s['wpm']:6.1f} wpm  {s['flag']:<12} {text}")

    counts = {}
    for s in pace["sentences"]:
        counts[s["flag"]] = counts.get(s["flag"], 0) + 1
    print(f"\nflag counts: {counts}")

    problems = sanity_checks(pace, len(words))
    if problems:
        print("\nSANITY PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nSANITY CHECKS PASSED: word conservation, monotonic sentences, plausible WPMs")
