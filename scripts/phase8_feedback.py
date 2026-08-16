"""Phase 8 - AI Feedback Generation.

Compiles every pipeline metric into one structured prompt, calls Ollama
(llama3.2:3b) once, and returns a single coaching paragraph for the
contract's ai_feedback field.

Exposes compile_metrics() and generate_feedback() for the Phase 9
pipeline; run directly for the standalone test:

    .venv\\Scripts\\python.exe scripts\\phase8_feedback.py [audio.wav]
"""
import json
import sys
import time
from pathlib import Path

import requests

from phase1_stt import transcribe
from phase2_pace import analyze_pace
from phase3_fillers import analyze_fillers
from phase4_audio import analyze_audio
from phase5_confidence import confidence_score
from phase6_grammar import check_grammar

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"

SYSTEM_PROMPT = (
    "You are a friendly, encouraging public speaking coach reviewing a student's "
    "practice speech. You will receive a JSON summary of measured speech metrics. "
    "Write ONE coaching feedback paragraph (80-130 words) that: opens with something "
    "specific they did well; references their actual numbers (pace in WPM, filler "
    "words, pauses, pitch variation, confidence score); gives 2-3 concrete, actionable "
    "improvements; ends with encouragement. Plain text only - no markdown, no lists, "
    "no headings. Use ONLY the numbers given in the data; never invent metrics. "
    "Fields ending in _verdict state whether a metric is good or bad. NEVER "
    "contradict a verdict: if a verdict says SLOW, MONOTONE, MODERATE, HIGH or "
    "PROBLEM, that metric MUST be described as an improvement area, never as a "
    "strength, and never called good, fine or within range. Judge pace ONLY by "
    "overall_wpm and its verdict; articulation_wpm is a diagnostic number, "
    "never praise it. Do not invent units: pitch_variance is a unitless ratio, "
    "never write 'Hz' after it."
)


def build_llm_metrics(stt: dict, pace: dict, fillers: dict, audio: dict,
                      grammar: dict, cs: dict) -> dict:
    """Shape already-computed phase outputs into the coach-prompt JSON."""
    # 1-word sentences yield meaningless WPM (one 0.3s word = ~200 wpm),
    # so they are excluded from the LLM's flag counts and worst-sentence pick
    real_sentences = [s for s in pace["sentences"] if s["word_count"] >= 2]
    flag_counts: dict[str, int] = {}
    for s in real_sentences:
        flag_counts[s["flag"]] = flag_counts.get(s["flag"], 0) + 1
    worst = min(real_sentences, key=lambda s: s["wpm"], default=None)

    # Pre-computed verdicts: a 3B model re-interpreting raw numbers gets
    # bands wrong (e.g. calls 94 wpm "ideal"); the prompt forces these.
    wpm = pace["wpm_overall"]
    filler_count = fillers["filler_count"]
    pitch_cv = audio["pitch_variance"]
    verdicts = {
        "pace": {"below_ideal_slow": "SLOW - below the ideal range, must speed up",
                 "within_ideal_range": "GOOD - within the ideal range",
                 "slightly_fast": "SLIGHTLY FAST - a touch above ideal",
                 "too_fast": "TOO FAST - must slow down"}[
            "below_ideal_slow" if wpm < 120 else
            "within_ideal_range" if wpm <= 150 else
            "slightly_fast" if wpm <= 160 else "too_fast"],
        "filler": {"low": "GOOD - few fillers",
                   "moderate": "MODERATE - reduce further",
                   "high": "HIGH - prioritize reducing"}[
            "low" if filler_count <= 1 else "moderate" if filler_count <= 4 else "high"],
        "pitch": {"monotone": "MONOTONE - must vary more",
                  "fairly_flat": "FAIRLY FLAT - add more variation",
                  "expressive": "GOOD - expressive"}[
            "monotone" if pitch_cv < 0.08 else
            "fairly_flat" if pitch_cv <= 0.12 else "expressive"],
        "pause": "PROBLEM - long dead-air pause present" if audio["longest_pause_s"] > 5
                 else "GOOD - reasonable pauses",
    }

    return {
        "transcript": stt["text"],
        "pace": {
            # rounded so the LLM quotes the same integers the contract shows
            "overall_wpm": round(wpm),
            "overall_wpm_verdict": verdicts["pace"],
            "articulation_wpm": round(pace["wpm_articulation"]),
            "ideal_range": "120-150 wpm",
            "sentence_flags": flag_counts,
            "slowest_sentence": ({"text": worst["text"][:80], "wpm": worst["wpm"]}
                                 if worst else None),
        },
        "fillers": {
            "count": filler_count,
            "count_verdict": verdicts["filler"],
            "breakdown": fillers["filler_breakdown"],
            "per_10_words": round(filler_count
                                  / max(fillers["word_count"], 1) * 10, 2),
            "spike_location": (max(fillers["thirds"], key=fillers["thirds"].get)
                               if filler_count else None),
        },
        "voice": {
            "pitch_variance": pitch_cv,
            "pitch_variance_verdict": verdicts["pitch"],
            "mean_pitch_hz": audio["pitch_mean_hz"],
            "pause_count": audio["pause_count"],
            "total_pause_s": audio["total_pause_s"],
            "longest_pause_s": audio["longest_pause_s"],
            "pauses_verdict": verdicts["pause"],
        },
        "grammar_issue_count": len(grammar["issues"]),
        "grammar_issues": [{"message": i["message"], "excerpt": i["excerpt"]}
                           for i in grammar["issues"][:3]],
        # headline rounded to match the contract's int confidence_score,
        # so the LLM quotes the same number the frontend displays
        "confidence": {"confidence_score": round(cs["confidence_score"]),
                       "components": cs["components"]},
    }


def compile_metrics(audio_path: str | Path) -> dict:
    """Run Phases 1-6, then shape everything the coach prompt needs."""
    audio_path = Path(audio_path)
    stt = transcribe(audio_path)
    pace = analyze_pace(stt["words"])
    fillers = analyze_fillers(stt["words"], audio_path)
    audio = analyze_audio(audio_path)
    grammar = check_grammar(stt["text"])
    cs = confidence_score(pace, fillers, audio)
    return build_llm_metrics(stt, pace, fillers, audio, grammar, cs)


def generate_feedback(metrics: dict, model: str = MODEL,
                      timeout_s: int = 180) -> dict:
    """One Ollama chat call -> coaching paragraph."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(metrics, indent=2, default=str)},
        ],
        "stream": False,
        # num_ctx explicit: Ollama's small default window would silently
        # truncate the transcript+metrics on longer speeches
        "options": {"temperature": 0.4, "num_predict": 300, "num_ctx": 8192},
    }
    resp = requests.post(OLLAMA_URL, json=payload, timeout=timeout_s)
    resp.raise_for_status()
    data = resp.json()
    return {
        "feedback": data["message"]["content"].strip(),
        "eval_count": data.get("eval_count", 0),
        "total_s": round(data.get("total_duration", 0) / 1e9, 1),
    }


def sanity_checks(feedback: dict, metrics: dict) -> list[str]:
    problems = []
    text = feedback["feedback"]
    words = text.split()
    if not 40 <= len(words) <= 220:
        problems.append(f"feedback length {len(words)} words outside 40-220")
    if not any(ch.isdigit() for ch in text):
        problems.append("feedback cites no numbers - prompt requires real metrics")
    if "*" in text or "#" in text or "- " in text[:5]:
        problems.append("feedback contains markdown despite instructions")
    return problems


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    targets = [Path(sys.argv[1])] if len(sys.argv) > 1 else [
        root / "test_sample.wav", root / "test_sample_2.wav"]

    for audio in targets:
        t0 = time.time()
        metrics = compile_metrics(audio)
        t_metrics = time.time() - t0
        t0 = time.time()
        fb = generate_feedback(metrics)
        t_llm = time.time() - t0

        print(f"\n=== {audio.name} ===")
        print(f"metrics: {t_metrics:.1f}s | llm: {fb['total_s']}s "
              f"({fb['eval_count']} tokens, "
              f"{fb['eval_count']/max(fb['total_s'],0.01):.0f} tok/s)")
        print(f"confidence {metrics['confidence']['confidence_score']}/100, "
              f"wpm {metrics['pace']['overall_wpm']}, "
              f"fillers {metrics['fillers']['count']}, "
              f"pauses {metrics['voice']['pause_count']}")
        print(f"\nAI FEEDBACK:\n  {fb['feedback']}")

        problems = sanity_checks(fb, metrics)
        if problems:
            print("  SANITY PROBLEMS:")
            for p in problems:
                print(f"    - {p}")
            sys.exit(1)
    print("\nSANITY CHECKS PASSED on all samples")
