"""Phase 3 - Filler Word Detection.

Two honest sources, combined:
  1. Transcript keywords from the canonical (prompt-free) whisper pass.
     Context guards for ambiguous words (like/so).
  2. Vocalized pauses detected acoustically in gaps between canonical words
     (librosa/pyin voiced-energy check) - catches um/ah that whisper deleted
     or transmuted into function words. No second transcription pass.

Exposes analyze_fillers() for the Phase 9 pipeline; run directly for the
standalone test:

    .venv\\Scripts\\python.exe scripts\\phase3_fillers.py [audio.wav]
"""
import sys
from pathlib import Path

import librosa
import numpy as np

from phase1_stt import transcribe
from phase2_pace import split_sentences
from phase4_audio import load_audio_16k

# --- tier 1: vocal fillers, always counted when transcribed ---------------
CORE_FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "ahh", "hmm", "mm"}

# variant -> canonical breakdown key
CANONICAL = {"umm": "um", "uhh": "uh", "erm": "er", "ahh": "ah", "mm": "um"}

# --- tier 2: discourse fillers, counted with context guards ----------------
# 'like' is NOT a filler after these (verb-ish use: "I like", "sounds like")
LIKE_PREV_BLOCK = {"i", "you", "we", "they", "he", "she", "it", "people",
                   "look", "looks", "looked", "feel", "feels", "felt",
                   "sound", "sounds", "sounded", "seem", "seems", "seemed",
                   "something", "nothing", "would", "'d"}
ALWAYS_DISCOURSE = {"actually", "basically", "literally"}  # no guard needed for MVP
BIGRAMS = {("you", "know"): "you know"}

# --- vocalized-pause (acoustic) tuning -------------------------------------
GAP_MIN_S = 0.4          # gaps shorter than this can't hide a filler
VOICED_FRAC_MIN = 0.35   # fraction of pyin-voiced frames to call it speech
RMS_OVER_FLOOR = 2.0     # gap RMS must exceed noise floor by this factor


def _norm(word: str) -> str:
    return word.strip().strip(".,!?\"'").lower()


def detect_transcript_fillers(words: list[dict]) -> list[dict]:
    """Canonical-pass fillers with context guards -> list of filler records."""
    sentence_starts = {id(ws[0]) for ws in split_sentences(words)}
    out = []
    skip_next = False
    for i, w in enumerate(words):
        if skip_next:
            skip_next = False
            continue
        norm = _norm(w["word"])
        key, hit = None, False

        if norm in CORE_FILLERS:
            key, hit = CANONICAL.get(norm, norm), True
        elif norm == "so" and (id(w) in sentence_starts or i == 0):
            key, hit = "so", True                      # discourse-marker 'so'
        elif norm in ALWAYS_DISCOURSE:
            key, hit = norm, True
        elif norm == "like":
            prev = _norm(words[i - 1]["word"]) if i > 0 else ""
            nxt = _norm(words[i + 1]["word"]) if i + 1 < len(words) else ""
            if prev not in LIKE_PREV_BLOCK and nxt != "to":
                key, hit = "like", True
        else:
            for (w1, w2), canon in BIGRAMS.items():
                if norm == w1 and i + 1 < len(words) and _norm(words[i + 1]["word"]) == w2:
                    key, hit = canon, True
                    skip_next = True
                    break
        if hit:
            out.append({"key": key, "start": w["start"], "end": w["end"],
                        "source": "transcript", "text": w["word"]})
    return out


def detect_vocalized_pauses(words: list[dict], audio_path: str | Path) -> list[dict]:
    """Gaps between words that contain voiced energy -> untranscribed um/ah."""
    y, sr = load_audio_16k(str(audio_path))
    frame_rms = librosa.feature.rms(y=y, frame_length=512, hop_length=256)[0]
    floor = float(np.percentile(frame_rms, 20))
    thresh = max(floor * RMS_OVER_FLOOR, 0.005)

    out = []
    for i in range(1, len(words)):
        gs, ge = words[i - 1]["end"], words[i]["start"]
        if ge - gs < GAP_MIN_S:
            continue
        seg = y[int(gs * sr):int(ge * sr)]
        if len(seg) < int(0.3 * sr):
            continue
        rms = librosa.feature.rms(y=seg, frame_length=512, hop_length=256)[0]
        if float(np.median(rms)) < thresh:
            continue                                   # actual silence
        # voiced_flag (found a periodic pitch) is the reliable mumble-proof
        # signal; voiced_prob runs low on quiet/unclear fillers and is not used
        _, voiced_flag, _ = librosa.pyin(
            seg, fmin=70, fmax=500, sr=sr, frame_length=1024)
        flag = np.nan_to_num(voiced_flag)
        if flag.mean() >= VOICED_FRAC_MIN:
            out.append({"key": "vocalized_pause", "start": round(gs, 2),
                        "end": round(ge, 2), "source": "audio",
                        "text": "(untranscribed um/ah)"})
    return out


def analyze_fillers(words: list[dict], audio_path: str | Path) -> dict:
    fillers = detect_transcript_fillers(words) + detect_vocalized_pauses(words, audio_path)

    breakdown = {}
    for f in fillers:
        breakdown[f["key"]] = breakdown.get(f["key"], 0) + 1

    thirds = {"start": 0, "middle": 0, "end": 0}
    if words:
        t0, t1 = words[0]["start"], words[-1]["end"]
        span = max(t1 - t0, 1e-6)
        for f in fillers:
            frac = (f["start"] - t0) / span
            bucket = "start" if frac < 1 / 3 else "middle" if frac < 2 / 3 else "end"
            thirds[bucket] += 1

    return {"filler_count": len(fillers), "filler_breakdown": breakdown,
            "fillers": fillers, "thirds": thirds,
            "word_count": len(words)}


def sanity_checks(result: dict, words: list[dict]) -> list[str]:
    problems = []
    if result["filler_count"] != sum(result["filler_breakdown"].values()):
        problems.append("breakdown does not sum to filler_count")
    if result["filler_count"] != sum(result["thirds"].values()):
        problems.append("thirds do not sum to filler_count")
    dur = words[-1]["end"] if words else 0
    for f in result["fillers"]:
        if not 0 <= f["start"] <= f["end"] <= dur + 0.5:
            problems.append(f"filler outside audio: {f}")
    return problems


if __name__ == "__main__":
    default_audio = Path(__file__).resolve().parent.parent / "test_sample.wav"
    audio = Path(sys.argv[1]) if len(sys.argv) > 1 else default_audio

    result = transcribe(audio)
    words = result["words"]
    fillers = analyze_fillers(words, audio)

    print(f"file={audio.name} | words={len(words)} | transcribe {result['timings']['transcribe_s']}s")

    print(f"\nFILLERS DETECTED ({fillers['filler_count']}):")
    if fillers["fillers"]:
        for f in fillers["fillers"]:
            print(f"  {f['start']:6.2f}-{f['end']:6.2f}s  [{f['source']:<9}] {f['key']}")
    else:
        print("  (none)")

    print(f"\nbreakdown: {fillers['filler_breakdown']}")
    spike = max(fillers['thirds'], key=fillers['thirds'].get) \
        if fillers["filler_count"] else "none"
    print(f"thirds:    {fillers['thirds']}  (density spike: {spike})")
    per10 = fillers['filler_count'] / max(len(words), 1) * 10
    print(f"rate: {per10:.1f} fillers per 10 words")

    problems = sanity_checks(fillers, words)
    if problems:
        print("\nSANITY PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nSANITY CHECKS PASSED: counts consistent, all fillers within duration")
