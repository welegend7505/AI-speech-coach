# CONTEXT.md

## Project Overview
**Name:** AI Speech Practice Coach (working title)
**Type:** Hackathon project — not a commercial product
**Developer:** Solo developer
**Problem Statement:** Build an AI-based public speaking and speech practice coach. The system records a student's practice speech and gives free, open-source AI feedback on:
- Filler words
- Clarity
- Confidence level
- Pace
- Grammar
- Pronunciation (word-level coaching)

**Core requirement:** The solution must be free and open-source — all core AI components should be able to run without paid API keys.

---

## Why This Project (Positioning)
Several closed-source commercial apps already exist in this space (Orai, Orato, Speeko, Poised, VirtualSpeech, Articulate AI, boterview). They generally cover delivery feedback (pace, filler words, tone) but do not clearly offer:
1. **Grammar checking** integrated into speech feedback
2. **Word-level pronunciation coaching** (syllable breakdown + reference audio + retry practice)
3. **Fully open-source, locally-runnable** architecture

This project's differentiation is completeness (grammar + pronunciation + delivery in one tool) and full open-source accessibility — not a business/commercial angle. Framing throughout this project must stay hackathon-appropriate: focus on technical execution and problem-solution fit, not pricing/market comparisons.

---

## Tech Stack

### Frontend
- **Next.js (React)** — UI + API routes
- **MediaRecorder API** (native browser) — audio recording
- **Tailwind CSS** — styling
- **Recharts** — growth tracking charts
- **Supabase JS Client** — auth + direct history queries from frontend

### Backend
- **FastAPI (Python)** — API server hosting the AI pipeline
- **faster-whisper** — speech-to-text with word-level timestamps
- **Librosa** — pitch/energy/pause analysis
- **LanguageTool API** — grammar checking (free, hosted)
- **CMU Pronouncing Dictionary** (`pronouncing` / `nltk`) — pronunciation/syllable breakdown
- **Piper TTS** — open-source reference pronunciation audio
- **Ollama + Llama 3.2 (3B) / Mistral 7B** — local LLM for natural-language coaching feedback
- **Supabase Python Client** — writes analysis results and session history

### Database & Auth
- **Supabase (Postgres)** — sessions, metrics, pronunciation history
- **Supabase Auth** — built-in login/signup

### Dev/Infra
- **Python venv**, **Node.js/npm**
- Local hosting (laptop-run) for hackathon demo
- **Groq API** (free tier) as fallback if local Whisper/Ollama inference is too slow live

---

## System Architecture (Summary)

```
Browser (record audio)
      │
      ▼
Next.js API Route ──► FastAPI Backend
                          │
        ┌─────────────────┼──────────────────┐
        ▼                 ▼                  ▼
  faster-whisper      Librosa            LanguageTool
  (transcript)      (confidence)       (grammar issues)
        │                 │                  │
        └─────────────────┴──────────────────┘
                          │
                          ▼
                 Ollama (Llama/Mistral)
              → natural language feedback
                          │
                          ▼
                 Supabase (store session)
                          │
                          ▼
              Frontend Dashboard (charts, history)
```

Full component-level architecture and Mermaid diagram exist in the project's `system-architecture.md` — refer to it for detailed layer breakdown if needed.

---

## Response Contract (Backend → Frontend)
This is the fixed JSON shape the `/analyze` endpoint must always return. Do not change field names without updating this file.

```json
{
  "transcript": "string",
  "wpm": 132,
  "filler_count": 5,
  "filler_breakdown": { "um": 3, "like": 2 },
  "grammar_issues": [
    { "message": "Subject-verb agreement error", "position": [12, 18] }
  ],
  "confidence_score": 74,
  "pitch_variance": 0.42,
  "pause_count": 3,
  "ai_feedback": "Great energy in your opening! Try slowing down slightly during your main points..."
}
```

---

## Feature Scope

| Feature | What "building it" means |
|---|---|
| **Pace analysis + coaching** | WPM from Whisper timestamps + detecting pace variation (rushing/dragging per sentence) + defined ideal ranges (120-150 WPM) with rule-based feedback phrasing |
| **Confidence scoring formula** | Weighted formula combining pace consistency + pitch variance (Librosa) + pause frequency/length + filler word density → single 0-100 score. Draft weighting: 30% pace consistency, 30% pitch variance, 20% pause quality, 20% filler density — adjustable after testing |
| **Filler word detection + pattern analysis** | Keyword matching for detection; bucket transcript into thirds by time to detect where filler density spikes (e.g., "fillers spike in the middle third") |
| **Pronunciation coaching** | Lightweight version (default/MVP): CMU dict syllable + stress breakdown + Piper TTS reference audio + Whisper re-transcription match check (correct/retry). **Practice-until-mastery loop (added):** after an incorrect attempt, the system loops the student back into another try rather than stopping at one check — with escalating feedback (attempt 1-2: replay reference audio; attempt 3+: highlight the likely wrong syllable and slow down the reference audio). A word is marked "mastered" after a defined number of consecutive correct attempts (default: 2). Attempt count and mastery status are tracked per word per user, feeding into growth tracking. Pace/pitch analysis is intentionally NOT applied to single-word pronunciation practice — that stays limited to full-speech recordings via the main pipeline (Phases 2, 4, 5); word practice is scoped purely to pronunciation accuracy. Full version (stretch goal, only if time allows): wav2vec2 phoneme-level comparison for detailed syllable-level accuracy scoring, replacing the simple word-match check |
| **Growth tracking over time** | Store session history in Supabase; display trend charts (filler count, pace, confidence score, pronunciation mastery) via Recharts on the dashboard — no AI involved, pure data/product work |
| **Unified AI orchestration** | Single FastAPI endpoint that runs all pipeline stages, compiles their outputs into a structured prompt, and calls Ollama once to generate one coherent feedback paragraph — this is the core integration layer and primary value-add of the project |
| **Website/UI** | Recording interface, feedback display, pronunciation practice page, growth dashboard — built only after the full pipeline works and is tested via API calls (curl/Postman) |

---

## Build Phases (AI Pipeline — Build First, No UI)

Each phase must be built and verified independently before moving to the next.

- **Phase 0 — Environment Setup:** venv, install all libraries, pull Ollama model, install Piper TTS, record fixed test audio file (`test_sample.wav`)
- **Phase 1 — Speech-to-Text:** faster-whisper transcription with word-level timestamps
- **Phase 2 — Pace Analysis:** overall + per-sentence WPM, rushing/dragging flags
- **Phase 3 — Filler Word Detection:** keyword-based count + breakdown + segment-based pattern detection
- **Phase 4 — Audio Feature Analysis:** Librosa-based pitch variance, energy, pause detection
- **Phase 5 — Confidence Score Formula:** combine Phase 2/3/4 outputs into single 0-100 score
- **Phase 6 — Grammar Check:** LanguageTool API integration, parsed issue list
- **Phase 7 — Pronunciation Module (lightweight):** CMU dict breakdown + Piper TTS reference audio
- **Phase 7B — Pronunciation Practice-Until-Mastery Loop:** retry loop with escalating feedback, attempt tracking, and mastery status per word (builds on Phase 7, no pace/pitch analysis on single words)
- **Phase 8 — AI Feedback Generation:** structured prompt combining all metrics → Ollama → natural coaching text
- **Phase 9 — Full Pipeline Integration:** single `pipeline.py`/function running Phases 1–8 end-to-end, tested on multiple sample recordings
- **Phase 10 — Wrap as API:** FastAPI `POST /analyze` endpoint, tested via curl/Postman

**Only after Phase 10 is verified working does frontend/UI development begin.**

---

## Build Phases (Frontend — Build After Backend Phases 0-15)

Each phase must be built and verified independently before moving to the next. Backend (Phases 0-15) is complete before starting these.

- **Phase F0 — Frontend Project Setup:** Next.js app init, Tailwind config, Supabase JS client setup, environment variables for backend API URL + Supabase keys, folder structure per the design system defined below
- **Phase F1 — Design System & Shared Components:** color palette, typography, spacing tokens, and core reusable components (buttons, cards, score displays, loading states) built once and reused everywhere — prevents inconsistent styling across pages
- **Phase F2 — Recorder Component:** MediaRecorder-based audio recording UI, with clear recording/stop/playback states
- **Phase F3 — Practice Page:** full flow — record → submit to /analyze → loading state → render metrics panel, grammar issues, and AI feedback card
- **Phase F4 — Auth Pages:** login/signup UI wired to Supabase Auth (or DEV_MODE fallback if real keys aren't ready), session persistence across page loads
- **Phase F5 — Pronunciation Practice Page:** word input/selection → syllable breakdown + reference audio playback → record attempt → practice-until-mastery loop UI (Phase 7B) with escalating feedback states
- **Phase F6 — Dashboard / Growth Tracking Page:** fetch session history + pronunciation history from backend, render trend charts (WPM, filler count, confidence score over time) and pronunciation mastery list
- **Phase F7 — Polish & Responsive Pass:** loading states, empty states, error states, mobile responsiveness check, final visual consistency pass across all pages

**Design direction:** This should feel calm, encouraging, and modern — not clinical or exam-like, since the product is coaching a nervous speaker. Avoid harsh reds for mistakes; favor warm, constructive framing (see Phase F1 prompt for full direction).

---

## Constraints & Reminders

- This is a **hackathon project**, not a commercial product — no pricing, business, or monetization content anywhere in code, comments, or copy
- **Solo developer** — scope must stay realistic for one person under time pressure
- All core AI tools must remain **free/open-source** and ideally runnable locally
- If a planned tool underperforms in this environment, a lighter fallback is acceptable but must be explicitly flagged, not silently swapped
- The response JSON contract is fixed — frontend work depends on it staying stable