"""Phase 1 - Speech-to-Text.

faster-whisper transcription with word-level timestamps (word, start, end,
confidence). Exposes transcribe() for the Phase 9 pipeline; run directly
for the Phase 1 standalone test:

    .venv\\Scripts\\python.exe scripts\\phase1_stt.py [audio.wav]
"""
import sys
import time
from pathlib import Path

from faster_whisper import WhisperModel

MODEL_SIZE = "small"    # CPU-friendly quality/speed balance (fallback: "base")
COMPUTE_TYPE = "int8"   # quantized = faster on CPU, minimal accuracy loss

# Loaded once per process, reused by every transcribe() call (the API server
# would otherwise pay the model-load cost on every request).
_MODEL: WhisperModel | None = None


def _get_model() -> WhisperModel:
    global _MODEL
    if _MODEL is None:
        _MODEL = WhisperModel(
            MODEL_SIZE, device="cpu", compute_type=COMPUTE_TYPE, cpu_threads=8
        )
    return _MODEL


def transcribe(audio_path: str | Path) -> dict:
    """Transcribe audio file -> dict with text, language, duration,
    a list of {word, start, end, confidence} entries, and timings."""
    t0 = time.time()
    model = _get_model()
    t1 = time.time()
    segments, info = model.transcribe(str(audio_path), word_timestamps=True, vad_filter=True)

    words = []
    texts = []
    for seg in segments:
        if seg.text.strip():
            texts.append(seg.text.strip())
        for w in seg.words:
            start = round(w.start, 2)
            end = round(w.end, 2)
            if end <= start:  # whisper occasionally emits zero-length words
                end = round(start + 0.01, 2)
            words.append({
                "word": w.word.strip(),
                "start": start,
                "end": end,
                "confidence": round(w.probability, 3),
            })
    t2 = time.time()

    return {
        "text": " ".join(texts),
        "language": info.language,
        "language_probability": round(info.language_probability, 3),
        "duration": round(info.duration, 2),
        "words": words,
        "timings": {"model_load_s": round(t1 - t0, 1), "transcribe_s": round(t2 - t1, 1)},
    }


def sanity_checks(result: dict) -> list[str]:
    """Mechanical checks: monotonic timestamps, inside duration, language."""
    problems = []
    if result["language"] != "en":
        problems.append(f"language detected as {result['language']!r} (expected 'en')")

    prev_end = 0.0
    for i, w in enumerate(result["words"]):
        if w["start"] < prev_end - 0.05:  # small overlaps/jitter are normal
            problems.append(f"word {i} ({w['word']!r}) starts {w['start']}s before previous word ends {prev_end}s")
        if w["end"] < w["start"]:  # zero-length was normalized in transcribe()
            problems.append(f"word {i} ({w['word']!r}) has end < start")
        if w["end"] > result["duration"] + 1.0:
            problems.append(f"word {i} ({w['word']!r}) ends {w['end']}s beyond audio duration {result['duration']}s")
        prev_end = max(prev_end, w["end"])
    return problems


def _print_words(words: list[dict]) -> None:
    for w in words:
        print(f"  {w['start']:6.2f} - {w['end']:6.2f}s  conf={w['confidence']:.2f}  {w['word']}")


if __name__ == "__main__":
    default_audio = Path(__file__).resolve().parent.parent / "test_sample.wav"
    audio = Path(sys.argv[1]) if len(sys.argv) > 1 else default_audio

    result = transcribe(audio)
    timings = result["timings"]

    n_words = len(result["words"])
    if n_words == 0 or result["duration"] <= 0:
        print(f"NO SPEECH DETECTED in {audio.name} "
              f"({n_words} words, {result['duration']}s audio)")
        sys.exit(1)

    wpm_rough = n_words / result["duration"] * 60
    avg_conf = sum(w["confidence"] for w in result["words"]) / n_words

    print(f"model={MODEL_SIZE}/{COMPUTE_TYPE} on CPU | "
          f"load: {timings['model_load_s']}s | transcribe: {timings['transcribe_s']}s")
    print(f"language={result['language']} (p={result['language_probability']}) | "
          f"audio={result['duration']}s | words={len(result['words'])}")
    print(f"rough words/min over whole file (incl. silence): {wpm_rough:.0f} | "
          f"avg word confidence: {avg_conf:.3f}")

    print("\nTRANSCRIPT:")
    print(f"  {result['text']}")

    print("\nWORD TIMESTAMPS (first 15):")
    _print_words(result["words"][:15])
    print("WORD TIMESTAMPS (last 5):")
    _print_words(result["words"][-5:])

    problems = sanity_checks(result)
    if problems:
        print("\nSANITY PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nSANITY CHECKS PASSED: language=en, timestamps monotonic and within duration")
