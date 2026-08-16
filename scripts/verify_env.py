"""Phase 0 verification: every dependency imports cleanly, and the two
data-dependent ones (CMU dict, librosa DSP) actually work.

Run:  .venv\\Scripts\\python.exe scripts\\verify_env.py
"""
import importlib
import importlib.metadata as md
import sys

PACKAGES = [
    "faster-whisper",
    "librosa",
    "requests",
    "pronouncing",
    "nltk",
    "fastapi",
    "uvicorn",
    "python-multipart",
]

# pip name -> import name where they differ
ALIASES = {"faster-whisper": "faster_whisper", "python-multipart": "multipart"}


def importable(pkg: str) -> str:
    names = [ALIASES.get(pkg, pkg)]
    if pkg == "python-multipart":
        names.append("python_multipart")  # newer versions renamed the module
    last_exc = None
    for name in names:
        try:
            importlib.import_module(name)
            return md.version(pkg)
        except ImportError as exc:
            last_exc = exc
    raise last_exc


failures = []
for pkg in PACKAGES:
    try:
        print(f"  OK    {pkg:<17} {importable(pkg)}")
    except Exception as exc:
        failures.append(pkg)
        print(f"  FAIL  {pkg:<17} {exc}")

# Beyond bare imports: two things later phases actually depend on.
import pronouncing

print("\n  CMU dict  : phones_for_word('hello') ->",
      pronouncing.phones_for_word("hello")[0])

import librosa

print("  librosa   : 1s 440Hz test tone, shape",
      librosa.tone(440.0, sr=16000, length=16000).shape)

if failures:
    sys.exit(f"FAILED: {failures}")
print("\nALL DEPENDENCIES OK")
