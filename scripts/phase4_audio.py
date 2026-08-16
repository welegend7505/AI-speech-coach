"""Phase 4 - Audio Feature Analysis.

Librosa analysis of the raw recording (no transcript involved):
  - pitch: mean/std f0 (pyin) + coefficient of variation (pitch_variance)
  - energy: mean RMS in dBFS + frame-energy spread
  - pauses: energy-based silence inside the speech span (>=0.3s each),
    with lead/tail silence reported separately

Exposes analyze_audio() for the Phase 9 pipeline; run directly for the
standalone test:

    .venv\\Scripts\\python.exe scripts\\phase4_audio.py [audio.wav]
"""
import sys
from functools import lru_cache
from pathlib import Path

import librosa
import numpy as np

TOP_DB = 30          # frames >30dB below peak count as silence
MIN_PAUSE_S = 0.3    # shorter silent stretches are articulation, not pauses
FMIN, FMAX = 70, 500  # adult speech f0 range


@lru_cache(maxsize=4)
def load_audio_16k(path_str: str) -> tuple[np.ndarray, int]:
    """Decode audio once; shared by phase 3 and phase 4 (small cache).

    Keyed by path string so both passes over the same file reuse one decode.
    maxsize=4 bounds memory (~19MB per 5-min file) across API requests.
    """
    y, sr = librosa.load(path_str, sr=16000, mono=True)
    return y, sr


def analyze_audio(audio_path: str | Path) -> dict:
    y, sr = load_audio_16k(str(audio_path))
    duration = len(y) / sr

    # --- pitch ---------------------------------------------------------
    f0, voiced_flag, _ = librosa.pyin(
        y, fmin=FMIN, fmax=FMAX, sr=sr, frame_length=1024)
    flag = np.asarray(voiced_flag, dtype=bool)
    f0_voiced = f0[flag & ~np.isnan(f0)]
    if len(f0_voiced) >= 10:  # need real voiced material
        pitch_mean = float(np.mean(f0_voiced))
        pitch_std = float(np.std(f0_voiced))
        pitch_cv = round(pitch_std / pitch_mean, 3)
    else:
        pitch_mean = pitch_std = 0.0
        pitch_cv = 0.0
    voiced_ratio = round(float(flag.mean()), 3)

    # --- energy ----------------------------------------------------------
    rms = librosa.feature.rms(y=y, frame_length=512, hop_length=256)[0]
    mean_rms = float(np.mean(rms))
    mean_rms_db = round(20 * np.log10(mean_rms + 1e-9), 1)
    # dynamic range over speech frames only (silence frames would blow it up)
    speech_frames = rms[rms > rms.max() * 10 ** (-60 / 20)] if rms.max() > 0 else rms
    energy_std_db = round(float(np.std(20 * np.log10(speech_frames + 1e-9))), 1)

    # --- pauses (energy-based silence) ------------------------------------
    intervals = librosa.effects.split(y, top_db=TOP_DB)  # speech spans, samples
    spans = [(s / sr, e / sr) for s, e in intervals] if len(intervals) else []

    lead_silence = spans[0][0] if spans else duration
    tail_silence = duration - spans[-1][1] if spans else duration

    pauses = []
    for i in range(1, len(spans)):
        gap = spans[i][0] - spans[i - 1][1]
        if gap >= MIN_PAUSE_S:
            pauses.append({"start": round(spans[i - 1][1], 2),
                           "end": round(spans[i][0], 2),
                           "duration_s": round(gap, 2)})

    speech_time = sum(e - s for s, e in spans)
    speech_span = (spans[-1][1] - spans[0][0]) if spans else 0.0

    return {
        "duration_s": round(duration, 2),
        "pitch_mean_hz": round(pitch_mean, 1),
        "pitch_std_hz": round(pitch_std, 1),
        "pitch_variance": pitch_cv,               # CV: std/mean over voiced frames
        "voiced_ratio": voiced_ratio,
        "mean_rms": round(mean_rms, 5),
        "mean_rms_db": mean_rms_db,
        "energy_std_db": energy_std_db,
        "pause_count": len(pauses),
        "pauses": pauses,
        "total_pause_s": round(sum(p["duration_s"] for p in pauses), 2),
        "longest_pause_s": round(max((p["duration_s"] for p in pauses), default=0.0), 2),
        "lead_silence_s": round(lead_silence, 2),
        "tail_silence_s": round(tail_silence, 2),
        "speech_time_s": round(speech_time, 2),
        "speech_ratio_in_span": round(speech_time / speech_span, 3) if speech_span else 0.0,
    }


def sanity_checks(a: dict) -> list[str]:
    problems = []
    if not 60 <= a["pitch_mean_hz"] <= 300:
        problems.append(f"pitch mean {a['pitch_mean_hz']}Hz outside adult speech range")
    if a["pitch_mean_hz"] > 0 and not 0 < a["pitch_variance"] < 1:
        problems.append(f"pitch variance {a['pitch_variance']} not in (0,1)")
    if not -60 < a["mean_rms_db"] < 0:
        problems.append(f"mean energy {a['mean_rms_db']}dB not plausible")
    if a["total_pause_s"] >= a["duration_s"]:
        problems.append("total pause time >= audio duration")
    if a["longest_pause_s"] > a["duration_s"] * 0.8:
        problems.append(f"longest pause {a['longest_pause_s']}s suspiciously dominates file")
    for p in a["pauses"]:
        if not 0 <= p["start"] < p["end"] <= a["duration_s"]:
            problems.append(f"pause outside audio: {p}")
    if not 0.1 <= a["speech_ratio_in_span"] <= 0.98:
        problems.append(f"speech ratio {a['speech_ratio_in_span']} implausible")
    return problems


if __name__ == "__main__":
    default_audio = Path(__file__).resolve().parent.parent / "test_sample.wav"
    audio = Path(sys.argv[1]) if len(sys.argv) > 1 else default_audio

    a = analyze_audio(audio)

    print(f"file={audio.name} | duration={a['duration_s']}s")
    print(f"\nPITCH   mean={a['pitch_mean_hz']}Hz  std={a['pitch_std_hz']}Hz  "
          f"variance(CV)={a['pitch_variance']}  voiced_ratio={a['voiced_ratio']}")
    print(f"ENERGY  mean={a['mean_rms_db']}dBFS (rms {a['mean_rms']})  "
          f"spread={a['energy_std_db']}dB")
    print(f"PAUSES  count={a['pause_count']}  total={a['total_pause_s']}s  "
          f"longest={a['longest_pause_s']}s")
    for p in a["pauses"]:
        print(f"        {p['start']:6.2f}-{p['end']:6.2f}s  ({p['duration_s']}s)")
    print(f"        lead silence={a['lead_silence_s']}s  tail silence={a['tail_silence_s']}s")
    print(f"        speech={a['speech_time_s']}s  ratio in span={a['speech_ratio_in_span']}")

    problems = sanity_checks(a)
    if problems:
        print("\nSANITY PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nSANITY CHECKS PASSED: all values non-zero and in plausible ranges")
