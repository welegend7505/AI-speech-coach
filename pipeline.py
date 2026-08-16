"""Phase 9 - Full Pipeline Integration.

Single entry point: audio file -> CONTEXT.md response-contract JSON,
running Phases 1-8 end to end. If Ollama is down, ai_feedback falls back
to a deterministic rule-based paragraph so the contract never breaks.

    .venv\\Scripts\\python.exe pipeline.py [audio.wav ...]
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from phase1_stt import transcribe
from phase2_pace import analyze_pace
from phase3_fillers import analyze_fillers
from phase4_audio import analyze_audio
from phase5_confidence import confidence_score
from phase6_grammar import check_grammar
from phase8_feedback import build_llm_metrics, generate_feedback
from speak import speak_to_file, play_wav

CONTRACT_KEYS = {"transcript", "wpm", "filler_count", "filler_breakdown",
                 "grammar_issues", "confidence_score", "pitch_variance",
                 "pause_count", "ai_feedback", "feedback_audio"}

MIN_WORDS = 5          # below this the confidence formula has nothing to work with
MIN_SPEECH_S = 3.0     # below this WPM/pause metrics are statistically meaningless


class NoSpeechError(ValueError):
    """Audio contains no (or too little) speech to analyze."""


def _fallback_feedback(pace: dict, fillers: dict, audio: dict, cs: dict) -> str:
    """Deterministic coach paragraph when the LLM is unreachable."""
    tips = []
    wpm = pace["wpm_overall"]
    if wpm < 120:
        tips.append(f"your pace ({wpm:.0f} WPM) is below the 120-150 ideal, so aim slightly faster")
    elif wpm > 160:
        tips.append(f"your pace ({wpm:.0f} WPM) is above the ideal range, so slow down a little")
    if fillers["filler_count"] >= 3:
        tips.append(f"you used {fillers['filler_count']} filler words - replace them with a short silent pause")
    if audio["longest_pause_s"] > 5:
        tips.append(f"your longest pause was {audio['longest_pause_s']}s - keep dead air under 3 seconds")
    if audio["pitch_variance"] < 0.08:
        tips.append("vary your pitch more to sound engaging rather than monotone")
    if not tips:
        tips.append("your delivery metrics look healthy - keep practicing to lock them in")
    return ("Offline coach (AI feedback unavailable): "
            + "; ".join(tips) + f". Overall confidence: {cs['confidence_score']:.0f}/100.")


def run_pipeline(audio_path: str | Path) -> tuple[dict, dict]:
    """audio -> (contract dict, diagnostics dict). Never raises on LLM failure.

    Raises NoSpeechError if the audio has no usable speech (caller should
    turn that into a 4xx, not a 500)."""
    audio_path = Path(audio_path)
    timings: dict[str, float] = {}

    t0 = time.time()
    stt = transcribe(audio_path)
    timings["stt_s"] = round(time.time() - t0, 1)
    n_words = len(stt["words"])
    speech_span = (stt["words"][-1]["end"] - stt["words"][0]["start"]) if n_words else 0.0
    if n_words < MIN_WORDS or speech_span < MIN_SPEECH_S:
        raise NoSpeechError(
            f"no usable speech detected ({n_words} words, {speech_span:.1f}s "
            f"of speech; need >= {MIN_WORDS} words over >= {MIN_SPEECH_S:.0f}s). "
            "Record a few seconds of continuous speech and try again.")
    print(f"[pipeline] stt ok: {n_words} words, lang={stt['language']} "
          f"({timings['stt_s']}s)", flush=True)

    t0 = time.time()
    pace = analyze_pace(stt["words"])
    fillers = analyze_fillers(stt["words"], audio_path)
    audio = analyze_audio(audio_path)
    grammar = check_grammar(stt["text"])
    if grammar["error"]:
        print(f"[pipeline] WARNING grammar check degraded: {grammar['error']}",
              file=sys.stderr, flush=True)
    cs = confidence_score(pace, fillers, audio)
    timings["metrics_s"] = round(time.time() - t0, 1)
    print(f"[pipeline] metrics ok: wpm={pace['wpm_overall']} "
          f"fillers={fillers['filler_count']} pauses={audio['pause_count']} "
          f"confidence={cs['confidence_score']} ({timings['metrics_s']}s)", flush=True)

    t0 = time.time()
    try:
        feedback = generate_feedback(build_llm_metrics(stt, pace, fillers, audio, grammar, cs))["feedback"]
        llm_used = True
    except Exception as exc:  # requests errors, timeouts, ollama down
        print(f"[pipeline] LLM feedback failed ({exc}); using rule-based fallback", file=sys.stderr, flush=True)
        feedback = _fallback_feedback(pace, fillers, audio, cs)
        llm_used = False
    timings["llm_s"] = round(time.time() - t0, 1)
    print(f"[pipeline] llm ok: used={llm_used} ({timings['llm_s']}s)", flush=True)

    # Spoken feedback (Piper). Non-fatal: contract field is null on failure.
    try:
        spoken = speak_to_file(feedback, name=f"feedback_{audio_path.stem}")
        feedback_audio = spoken.relative_to(ROOT).as_posix()  # forward slashes
        print(f"[pipeline] spoken feedback ok: {feedback_audio}", flush=True)
    except Exception as exc:
        print(f"[pipeline] spoken feedback failed ({exc})", file=sys.stderr, flush=True)
        feedback_audio = None

    contract = {
        "transcript": stt["text"],
        "wpm": int(round(pace["wpm_overall"])),
        "filler_count": fillers["filler_count"],
        "filler_breakdown": fillers["filler_breakdown"],
        "grammar_issues": [{"message": i["message"], "position": i["position"]}
                           for i in grammar["issues"]],
        "confidence_score": int(round(cs["confidence_score"])),
        "pitch_variance": audio["pitch_variance"],
        "pause_count": audio["pause_count"],
        "ai_feedback": feedback,
        "feedback_audio": feedback_audio,
    }
    diagnostics = {"timings_s": timings, "llm_used": llm_used,
                   "confidence_components": cs["components"],
                   "words": len(stt["words"]),
                   "wpm_articulation": pace["wpm_articulation"]}
    return contract, diagnostics


def validate_contract(c: dict) -> list[str]:
    """Exact-shape check against CONTEXT.md's response contract."""
    problems = []
    if set(c) != CONTRACT_KEYS:
        problems.append(f"keys mismatch: extra={set(c)-CONTRACT_KEYS} missing={CONTRACT_KEYS-set(c)}")
    if not isinstance(c["transcript"], str) or not c["transcript"].strip():
        problems.append("transcript must be a non-empty string")
    if not isinstance(c["wpm"], int) or not 20 <= c["wpm"] <= 300:
        problems.append(f"wpm {c['wpm']!r} not int in [20,300]")
    if not isinstance(c["filler_count"], int) or c["filler_count"] < 0:
        problems.append("filler_count must be a non-negative int")
    if not isinstance(c["filler_breakdown"], dict) or \
            sum(c["filler_breakdown"].values()) != c["filler_count"]:
        problems.append("filler_breakdown must sum to filler_count")
    if not isinstance(c["grammar_issues"], list):
        problems.append("grammar_issues must be a list")
    else:
        for i, g in enumerate(c["grammar_issues"]):
            if set(g) != {"message", "position"} or not isinstance(g["message"], str):
                problems.append(f"grammar_issues[{i}] malformed")
            elif not (isinstance(g["position"], list) and len(g["position"]) == 2
                      and all(isinstance(x, int) for x in g["position"])):
                problems.append(f"grammar_issues[{i}].position must be [int, int]")
    if not isinstance(c["confidence_score"], int) or not 0 <= c["confidence_score"] <= 100:
        problems.append("confidence_score must be int in [0,100]")
    if not isinstance(c["pitch_variance"], (int, float)) or not 0 <= c["pitch_variance"] < 1:
        problems.append("pitch_variance must be float in [0,1)")
    if not isinstance(c["pause_count"], int) or c["pause_count"] < 0:
        problems.append("pause_count must be a non-negative int")
    if not isinstance(c["ai_feedback"], str) or len(c["ai_feedback"]) < 30:
        problems.append("ai_feedback must be a string of reasonable length")
    fa = c["feedback_audio"]
    if fa is not None:
        if not isinstance(fa, str) or not (ROOT / fa).is_file():
            problems.append(f"feedback_audio {fa!r} is not an existing file path")
    return problems


if __name__ == "__main__":
    argv = [a for a in sys.argv[1:] if a != "--play"]
    do_play = "--play" in sys.argv
    args = argv or [str(ROOT / "test_sample.wav"), str(ROOT / "test_sample_2.wav")]
    failures = 0
    for path in args:
        try:
            contract, diag = run_pipeline(path)
        except NoSpeechError as exc:
            print(f"\n{'='*70}\n{Path(path).name}\nSKIPPED: {exc}")
            failures += 1
            continue
        problems = validate_contract(contract)
        print(f"\n{'='*70}\n{Path(path).name}")
        print(f"timings {diag['timings_s']} | llm_used={diag['llm_used']} | "
              f"components {diag['confidence_components']}")
        print(json.dumps(contract, indent=2))
        if problems:
            failures += 1
            print("CONTRACT VIOLATIONS:")
            for p in problems:
                print(f"  - {p}")
        else:
            print("CONTRACT VALID")
        if do_play and contract["feedback_audio"]:
            print(f"speaking feedback aloud ({contract['feedback_audio']})...")
            play_wav(ROOT / contract["feedback_audio"])
    sys.exit(1 if failures else 0)
