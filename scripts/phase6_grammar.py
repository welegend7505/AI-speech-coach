"""Phase 6 - Grammar Check.

LanguageTool free hosted API over the transcript. Issues carry the
contract fields (message, position [start, end] char offsets) plus
rule/replacement context for the Phase 8 feedback prompt.

Exposes check_grammar() for the Phase 9 pipeline; run directly to test:

    .venv\\Scripts\\python.exe scripts\\phase6_grammar.py
"""
import sys
from pathlib import Path

import requests

from phase1_stt import transcribe

API_URL = "https://api.languagetool.org/v2/check"
TIMEOUT_S = 15

# rule IDs that are meaningless for spoken transcripts (STT artifacts);
# fill only with evidence
IGNORE_RULES: set[str] = set()

# category IDs to skip entirely. TYPOS (spelling) is meaningless for speech:
# nobody misspells a word aloud, and transcript spelling is whisper's guess,
# not the speaker's grammar (e.g. it flags real names like 'Gujar').
IGNORE_CATEGORIES: set[str] = {"TYPOS"}


def check_grammar(text: str, language: str = "en-US") -> dict:
    """text -> {error, issues: [{message, position, rule, replacement, excerpt}]}"""
    if not text.strip():
        return {"error": None, "issues": []}
    try:
        resp = requests.post(API_URL, data={"text": text, "language": language},
                             timeout=TIMEOUT_S)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        return {"error": f"LanguageTool API unreachable: {exc}", "issues": []}

    issues = []
    for m in data.get("matches", []):
        rule = m.get("rule", {}).get("id", "")
        category = m.get("rule", {}).get("category", {}).get("id", "")
        if rule in IGNORE_RULES or category in IGNORE_CATEGORIES:
            continue
        start, length = m["offset"], m["length"]
        issues.append({
            "message": m.get("message", ""),
            "position": [start, start + length],
            "rule": rule,
            "category": m.get("rule", {}).get("category", {}).get("name", ""),
            "replacement": m["replacements"][0]["value"] if m.get("replacements") else None,
            "excerpt": text[start:start + length],
        })
    issues.sort(key=lambda i: i["position"][0])
    return {"error": None, "issues": issues}


def sanity_checks(text: str, result: dict) -> list[str]:
    problems = []
    if result["error"]:
        problems.append(result["error"])
    starts = [i["position"][0] for i in result["issues"]]
    if starts != sorted(starts):
        problems.append("issues not sorted by position")
    for i in result["issues"]:
        s, e = i["position"]
        if not 0 <= s < e <= len(text):
            problems.append(f"position [{s},{e}] out of bounds for text len {len(text)}")
    return problems


def _report(label: str, text: str, result: dict) -> None:
    print(f"\n=== {label} ===")
    if result["error"]:
        print(f"  ERROR: {result['error']}")
        return
    if not result["issues"]:
        print("  no grammar issues found")
    for i in result["issues"]:
        s, e = i["position"]
        print(f"  [{s:3d}-{e:3d}] {i['excerpt']!r:20} -> {i['message']}"
              + (f"  (suggest: {i['replacement']!r})" if i["replacement"] else ""))


if __name__ == "__main__":
    # --- detector self-test: deliberately broken sentences ---------------
    bad = "He don't like apples and she go to school yesterday. They was happy."
    self_result = check_grammar(bad)
    _report("SELF-TEST (known-bad input)", bad, self_result)
    if len(self_result["issues"]) < 3:
        print("  SELF-TEST FAILED: expected >=3 issues (don't->doesn't, go->went, was->were)")
        sys.exit(1)
    if (p := sanity_checks(bad, self_result)):
        print(f"  SANITY PROBLEMS: {p}")
        sys.exit(1)
    print("  SELF-TEST PASSED: detector catches known errors")

    # --- real transcripts -------------------------------------------------
    root = Path(__file__).resolve().parent.parent
    all_ok = True
    for name in ("test_sample.wav", "test_sample_2.wav"):
        stt = transcribe(root / name)
        result = check_grammar(stt["text"])
        _report(name, stt["text"], result)
        problems = sanity_checks(stt["text"], result)
        if problems:
            print(f"  SANITY PROBLEMS: {problems}")
            all_ok = False
    if not all_ok:
        sys.exit(1)
    print("\nSANITY CHECKS PASSED: positions valid and sorted on all inputs")
