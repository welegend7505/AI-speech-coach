"""Convert any audio file (m4a/mp3/wav/etc.) to 16 kHz mono 16-bit WAV.

Needed because Windows Voice Recorder only outputs .m4a and this machine
has no system ffmpeg - PyAV (installed alongside faster-whisper) does the
decoding instead.

Usage: .venv\\Scripts\\python.exe scripts\\to_wav.py input.m4a [output.wav]
       (output defaults to input.wav next to the source file)
"""
import sys
import wave
from pathlib import Path

import av


def convert(src: Path, dst: Path) -> None:
    with av.open(str(src)) as container:
        stream = container.streams.audio[0]
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        with wave.open(str(dst), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(16000)
            for frame in container.decode(stream):
                # PyAV version differences: resample() returns either
                # (list, template) or a plain list.
                result = resampler.resample(frame)
                frames = result[0] if isinstance(result, tuple) else result
                for rf in frames:
                    out.writeframes(rf.to_ndarray().tobytes())
            # flush any samples still buffered in the resampler
            result = resampler.resample(None)
            frames = result[0] if isinstance(result, tuple) else result
            for rf in frames:
                out.writeframes(rf.to_ndarray().tobytes())
    print(f"wrote {dst}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".wav")
    convert(src, dst)
