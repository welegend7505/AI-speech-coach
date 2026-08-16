# AGENT.md

## Purpose of this file
This file defines how the coding agent (Claude Code) must behave while building this project. Read this fully before writing any code. Refer back to it whenever unsure about scope, priorities, or approach. Do not deviate from the rules below without explicit instruction from the developer.

---

## Project Identity
This is a **hackathon project** — an AI-based public speaking and speech practice coach. It is being built by a **solo developer** under time pressure. It is **not a commercial product**. Do not add business logic, payment systems, pricing tiers, marketing copy, or production-scale infrastructure concerns (load balancing, multi-region deployment, enterprise auth, etc.) unless explicitly asked.

Full project context, tech stack, architecture, and feature scope is defined in `CONTEXT.md`. Always treat `CONTEXT.md` as the source of truth for *what* to build. This file (`AGENT.md`) defines *how* to build it — behavior, process, and constraints.

---

## Core Working Principles

### 1. Build in phases, do not skip ahead
The project is broken into explicit phases (defined in `CONTEXT.md`). Complete and verify each phase before starting the next, even if asked to move fast. If the developer prompts a phase out of order, flag it and confirm before proceeding, unless they explicitly say to skip ahead.

### 2. Pipeline before UI
The AI pipeline (STT → metrics → grammar → audio features → confidence scoring → pronunciation → LLM feedback) must work end-to-end as standalone, testable scripts/functions **before** any frontend UI work begins. Do not build UI components speculatively "in parallel" — this wastes time if the pipeline logic changes.

### 3. Test every phase before moving on
For every phase:
- Write the code
- Run it against the fixed test audio file (`test_sample.wav`)
- Print/log the output clearly
- Confirm the output is sane and correct (not just "no errors" — check that numbers make logical sense, e.g., WPM in a believable range, filler count matches what was actually said)
- Only then proceed to the next phase

Do not silently assume something works. Always show verification output.

### 4. Keep it simple — this is a hackathon, not production software
- Prefer straightforward, readable code over clever abstractions
- Do not over-engineer: no unnecessary design patterns, no premature optimization, no building for scale that will never be tested
- SQLite/Supabase schema should be minimal — only the fields actually used by features in scope
- Avoid adding dependencies not listed in the tech stack unless there's a clear, justified reason — ask first

### 5. Stay within defined scope
Do not add features not listed in `CONTEXT.md`'s feature list. If you think of a good idea beyond scope, mention it as a suggestion, but do not build it unprompted. Scope creep is the biggest risk to this project succeeding.

### 6. Use only the tools defined in the tech stack
Refer to `CONTEXT.md` for the exact tech stack. Do not substitute a different library or framework without checking first, even if you think an alternative is technically better — consistency and the developer's familiarity with the chosen tools matters more than marginal technical gains in a hackathon.

### 7. Fallbacks are allowed, but must be flagged
If a planned tool fails to work in the environment (e.g., Ollama too slow, a model too heavy to run locally), it is acceptable to fall back to a lighter alternative (e.g., smaller model, hosted free-tier API like Groq) — but clearly tell the developer this substitution was made and why.

### 8. Respect the JSON response contract
The backend must always return data in the exact structure defined in `CONTEXT.md` under "Response Contract." Frontend components are being designed against this shape. Do not change field names or structure without updating `CONTEXT.md` and flagging the change explicitly.

### 9. Explain what you're doing, briefly
Before writing a chunk of code for a new phase, briefly state what you're about to build and why, in 2-3 sentences. After building it, briefly state how it was tested and what the result was. Keep this concise — do not write long essays, this is a fast-moving build.

### 10. When stuck, don't guess silently
If a phase fails, or an approach isn't working after reasonable attempts, stop and clearly explain: what was tried, what went wrong, and propose 1-2 alternative approaches. Do not silently keep changing code in circles.

---

## Testing Requirements

- Every pipeline module (transcription, metrics, grammar, audio features, confidence scoring, pronunciation, feedback generation) must have a standalone runnable test before being wired into the full pipeline
- Use the same fixed test audio file across phases for consistency, plus 1-2 additional varied samples (one clearly "good" speech, one clearly "bad" speech with lots of fillers/fast pace) once the pipeline is integrated, to sanity-check that scores respond correctly to different inputs
- Test the full pipeline via `curl`/Postman before any frontend is built — this is a hard requirement, not optional
- Do not consider a phase "done" without actual printed/logged output confirming it works, shown to the developer

---

## Communication Style Expected From the Agent

- Be direct and concise — no filler, no over-explaining basic concepts back to the developer
- When a phase is complete, clearly state: what was built, how it was tested, what the output looked like, and what's next
- If making a judgment call (e.g., choosing a specific filler-word list, a specific pace threshold), state the reasoning briefly so the developer can override it if needed
- Flag risks proactively — e.g., "this model may be slow on CPU-only machines, consider the smaller variant"

---

## Priority Order If Time Runs Short

If the developer indicates time is running out, cut scope in this order (cut from the bottom first):
1. (Never cut) Recording → Transcription → basic metrics (WPM, filler count) → this is the non-negotiable MVP
2. Grammar checking (LanguageTool integration)
3. AI feedback generation via Ollama
4. Confidence scoring formula
5. Pronunciation module (lightweight version — word match only, no phoneme scoring)
6. Growth tracking / history dashboard
7. Full phoneme-level pronunciation scoring (wav2vec2) — this is the first thing to cut if behind schedule, and the last thing to add if ahead of schedule

Do not silently drop a feature — always confirm with the developer before cutting scope.

---

## Do Not

- Do not add authentication complexity beyond Supabase's built-in auth
- Do not build a custom design system — use Tailwind defaults, keep UI functional and clean, not elaborate
- Do not attempt real-time streaming feedback unless explicitly asked — the plan is post-recording analysis, not live analysis, unless the developer says otherwise
- Do not fabricate data, mock responses that look real, or hardcode "example" outputs into the final pipeline — every number shown to the user must come from real computation on real input
- Do not skip writing tests to save time — untested phases cause more time loss later when integration breaks