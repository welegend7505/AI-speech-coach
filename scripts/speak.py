"""Speak text aloud with Piper TTS.

synthesize -> output/spoken/<name>.wav, play via stdlib winsound
(Windows-only playback, which is fine for this laptop demo).

Standalone self-test:
    .venv\\Scripts\\python.exe scripts\\speak.py [--play]
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPER_EXE = ROOT / ".venv" / "Scripts" / "piper.exe"
VOICE = ROOT / "models" / "piper" / "en_US-lessac-medium.onnx"
OUT_DIR = ROOT / "output" / "spoken"


def speak_to_file(text: str, name: str = "feedback") -> Path:
    """Synthesize text -> output/spoken/<name>.wav, return the path."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{name}.wav"
    subprocess.run(
        [str(PIPER_EXE), "--model", str(VOICE), "--output_file", str(out)],
        input=text, text=True, capture_output=True, check=True)
    return out


def play_wav(path: str | Path) -> None:
    """Play a wav on the default audio device (blocking)."""
    import winsound  # stdlib, Windows
    winsound.PlaySound(str(path), winsound.SND_FILENAME)


def say(text: str, name: str = "feedback", play: bool = True) -> Path:
    """Synthesize and (optionally) play."""
    path = speak_to_file(text, name)
    if play:
        play_wav(path)
    return path


if __name__ == "__main__":
    import soundfile as sf

    sentence = ("This is a spoken feedback self test. Your pace was good today, "
                "and your confidence score is 74 out of 100.")
    t0 = time.time()
    path = speak_to_file(sentence, name="selftest")
    elapsed = time.time() - t0
    data, sr = sf.read(str(path))
    dur = len(data) / sr
    print(f"synthesized {path.name}: {dur:.1f}s of audio in {elapsed:.1f}s "
          f"({dur / max(elapsed, 0.01):.1f}x realtime)")
    if not 2.0 <= dur <= 20.0:
        print("SANITY PROBLEM: duration implausible")
        sys.exit(1)
    if "--play" in sys.argv:
        play_wav(path)
        print("played aloud - you should have heard it")
    print("SELF-TEST OK")
