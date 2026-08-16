"use client";

// Vocalis recording studio — the pixel-perfect design as the practice page.
// Real loop: StudioRecorder (live mic) -> POST /analyze -> dark-panel results.
// The processing card's checklist advances on elapsed time but the last step
// never shows "done" until the real response lands — no fake completion.

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  AudioLines,
  Check,
  Gauge,
  Loader2,
  RefreshCw,
  SpellCheck2,
  Sparkles,
  Volume2,
  WandSparkles,
} from "lucide-react";
import RequireAuth from "@/components/RequireAuth";
import StudioRecorder from "@/components/StudioRecorder";
import { useAuth } from "@/components/AuthProvider";
import { apiPost, audioUrl } from "@/lib/apiClient";
import { blobToFile } from "@/lib/audio";

const FEATURES = [
  { icon: Gauge, label: "Real-time Pace Check" },
  { icon: SpellCheck2, label: "Grammar Parsing" },
  { icon: WandSparkles, label: "Filler Word Suppression" },
];

const NAV = [
  { href: "/pronunciation", label: "Pronunciation" },
  { href: "/dashboard", label: "Dashboard" },
];

/* ── Processing: skeleton result + live checklist (last step stays busy) ── */
function ProcessingCard() {
  const steps = [
    "Transcribing audio",
    "Measuring cadence & pace",
    "Parsing grammar structure",
    "Scoring delivery",
  ];
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const id = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => clearInterval(id);
  }, []);

  // rough pacing for the pipeline; the final step keeps spinning for however
  // long the local models actually take
  const done = Math.min(Math.floor(elapsed / 7), steps.length - 1);

  return (
    <div className="w-full max-w-xl">
      <div className="mb-8 flex flex-col items-center text-center">
        <div className="relative mb-6">
          <div className="absolute inset-0 animate-ping rounded-full bg-emerald-400/20" />
          <div className="relative grid h-16 w-16 place-items-center rounded-full border border-emerald-300/20 bg-slate-900">
            <Loader2 className="h-7 w-7 animate-spin text-emerald-300" />
          </div>
        </div>
        <h2 className="text-2xl font-semibold tracking-tight text-white sm:text-3xl">
          Analyzing your speech
        </h2>
        <p className="mt-2 text-sm text-slate-500">
          Calculating pace, grammar and clarity scores… {elapsed}s
        </p>
        {elapsed >= 45 && (
          <p className="mt-1 text-xs text-amber-300/80">
            Taking longer than usual — the local AI models are still working, hang tight.
          </p>
        )}
      </div>

      {/* Skeleton result card */}
      <div className="panel overflow-hidden p-6">
        <div className="flex items-center justify-between">
          <div className="space-y-2.5">
            <div className="skeleton h-3 w-24 rounded-full" />
            <div className="skeleton h-7 w-40 rounded-lg" />
          </div>
          <div className="skeleton h-14 w-14 rounded-full" />
        </div>

        <div className="my-6 h-px w-full bg-white/[0.06]" />

        <div className="grid grid-cols-3 gap-4">
          {[0, 1, 2].map((i) => (
            <div key={i} className="space-y-2.5">
              <div className="skeleton h-10 w-full rounded-lg" />
              <div className="skeleton h-2.5 w-3/4 rounded-full" />
            </div>
          ))}
        </div>

        <div className="mt-6 space-y-2.5">
          <div className="skeleton h-2.5 w-full rounded-full" />
          <div className="skeleton h-2.5 w-5/6 rounded-full" />
          <div className="skeleton h-2.5 w-2/3 rounded-full" />
        </div>
      </div>

      {/* Live step checklist */}
      <ul className="mt-6 space-y-3">
        {steps.map((step, i) => {
          const isDone = i < done;
          const isActive = i === done;
          return (
            <li
              key={step}
              className={`flex items-center gap-3 text-sm transition-colors duration-500 ${
                isDone ? "text-slate-300" : isActive ? "text-white" : "text-slate-600"
              }`}
            >
              <span
                className={`grid h-6 w-6 shrink-0 place-items-center rounded-full border transition-all duration-500 ${
                  isDone
                    ? "border-emerald-300/30 bg-emerald-400/15 text-emerald-300"
                    : isActive
                      ? "border-emerald-300/30 bg-slate-900 text-emerald-300"
                      : "border-white/10 bg-slate-900 text-slate-700"
                }`}
              >
                {isDone ? (
                  <Check className="h-3.5 w-3.5" />
                ) : isActive ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <span className="h-1.5 w-1.5 rounded-full bg-current" />
                )}
              </span>
              {step}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/* ── Results ────────────────────────────────────────────────────────── */
function ScoreRing({ score }) {
  const pct = Math.max(0, Math.min(100, Math.round(score ?? 0)));
  const C = 2 * Math.PI * 52;
  return (
    <div className="relative grid place-items-center">
      <svg viewBox="0 0 120 120" className="h-32 w-32 -rotate-90">
        <circle cx="60" cy="60" r="52" stroke="rgba(255,255,255,0.08)" strokeWidth="10" fill="none" />
        <circle
          cx="60" cy="60" r="52" stroke="url(#scoreGrad)" strokeWidth="10" fill="none"
          strokeLinecap="round" strokeDasharray={`${(pct / 100) * C} ${C}`}
          style={{ transition: "stroke-dasharray 1s ease" }}
        />
        <defs>
          <linearGradient id="scoreGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#6ee7b7" />
            <stop offset="100%" stopColor="#059669" />
          </linearGradient>
        </defs>
      </svg>
      <div className="absolute text-center">
        <p className="text-3xl font-semibold text-white tabular-nums">{pct}</p>
        <p className="text-[10px] uppercase tracking-widest text-slate-500">confidence</p>
      </div>
    </div>
  );
}

function Metric({ label, value, hint, tone }) {
  return (
    <div className="panel p-4 text-center">
      <p className={`text-xl font-semibold tabular-nums ${tone === "good" ? "text-emerald-300" : tone === "work" ? "text-amber-300" : "text-white"}`}>
        {value}
      </p>
      <p className="mt-1 text-xs text-slate-400">{label}</p>
      {hint && <p className="mt-0.5 text-[10px] text-slate-600">{hint}</p>}
    </div>
  );
}

function Results({ result, onReset }) {
  const paceGood = result.wpm >= 120 && result.wpm <= 150;
  return (
    <div className="w-full max-w-2xl space-y-5 animate-[fadeIn_0.5s_ease]">
      {/* Headline score */}
      <div className="panel flex flex-col items-center gap-5 p-6 sm:flex-row sm:justify-around">
        <ScoreRing score={result.confidence_score} />
        <div className="grid w-full max-w-sm grid-cols-2 gap-3">
          <Metric label="Pace" value={`${result.wpm} wpm`} hint="ideal 120–150"
            tone={paceGood ? "good" : "work"} />
          <Metric label="Filler words" value={result.filler_count}
            tone={result.filler_count <= 1 ? "good" : "work"} />
          <Metric label="Pauses" value={result.pause_count} />
          <Metric label="Pitch variety" value={result.pitch_variance?.toFixed?.(1) ?? result.pitch_variance} />
        </div>
      </div>

      {/* Coach feedback */}
      <div className="panel border-emerald-300/20 p-6">
        <div className="mb-2 flex items-center gap-2 font-medium text-emerald-300">
          <Sparkles size={18} /> Your coach says
        </div>
        <p className="leading-relaxed text-slate-200">{result.ai_feedback}</p>
        {result.feedback_audio && (
          <div className="mt-4 flex items-center gap-2 text-sm text-slate-400">
            <Volume2 size={16} />
            <audio controls src={audioUrl(result.feedback_audio)} className="h-9" preload="none" />
          </div>
        )}
      </div>

      {/* Transcript */}
      <div className="panel space-y-3 p-6">
        <h2 className="font-medium text-white">Your words</h2>
        <p className="leading-relaxed text-slate-400">{result.transcript}</p>
        {result.grammar_issues?.length > 0 && (
          <div className="space-y-2 pt-2">
            <h3 className="text-sm text-slate-500">
              A few sentences your coach would smooth out:
            </h3>
            <ul className="space-y-1.5">
              {result.grammar_issues.map((g, i) => (
                <li key={i}
                  className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3 py-2 text-sm text-amber-200">
                  {g.message}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="flex justify-center pb-4">
        <button
          onClick={onReset}
          className="inline-flex items-center gap-2 rounded-full bg-gradient-to-br from-emerald-300 to-emerald-500 px-6 py-3 text-sm font-semibold text-emerald-950 shadow-lg shadow-emerald-950/40 transition-transform hover:scale-[1.03] active:scale-95"
        >
          <RefreshCw size={16} /> Practice again
        </button>
      </div>
    </div>
  );
}

/* ── Page ───────────────────────────────────────────────────────────── */
function StudioInner() {
  const { token, session, signOut, devMode } = useAuth();
  const [phase, setPhase] = useState("record"); // record | processing | results | error
  const [recording, setRecording] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const abortRef = useRef(null);

  useEffect(() => () => abortRef.current?.abort(), []); // unmount cancels

  const analyze = async (blob) => {
    abortRef.current?.abort(); // never stack two analyses
    setPhase("processing");
    setError(null);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      const formData = new FormData();
      formData.append("file", blobToFile(blob, "practice"));
      const data = await apiPost("/analyze", {
        formData, token, signal: ctrl.signal, timeoutMs: 180000,
      });
      if (ctrl.signal.aborted) return; // user moved on mid-flight
      setResult(data);
      setPhase("results");
    } catch (err) {
      if (ctrl.signal.aborted) return; // cancelled, not failed
      setError(err);
      setPhase("error");
    }
  };

  const reset = () => {
    abortRef.current?.abort(); // Start over cancels any in-flight analysis
    abortRef.current = null;
    setResult(null);
    setError(null);
    setPhase("record");
  };

  return (
    <div className="relative flex min-h-screen flex-1 flex-col overflow-hidden bg-slate-950 text-slate-100">
      {/* Ambient gradients */}
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute left-1/2 top-[-10%] h-[520px] w-[520px] -translate-x-1/2 rounded-full bg-emerald-500/[0.07] blur-[120px]" />
        <div className="absolute bottom-[-15%] left-[10%] h-[420px] w-[420px] rounded-full bg-cyan-500/[0.05] blur-[120px]" />
        <div className="absolute bottom-[-10%] right-[8%] h-[380px] w-[380px] rounded-full bg-violet-500/[0.04] blur-[120px]" />
      </div>

      {/* Top bar */}
      <header className="relative z-10 flex items-center justify-between gap-3 px-6 py-6 lg:px-10">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl border border-emerald-300/20 bg-gradient-to-br from-emerald-400/20 to-cyan-400/5">
            <AudioLines className="h-4.5 w-4.5 text-emerald-300" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-semibold text-white">Vocalis AI</p>
            <p className="text-[11px] text-slate-500">Recording Studio</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {NAV.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              className="hidden rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-2 text-xs font-medium text-slate-400 transition-colors hover:bg-white/[0.06] hover:text-white sm:inline-flex"
            >
              {label}
            </Link>
          ))}
          {session && !devMode && (
            <button
              onClick={signOut}
              className="rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-2 text-xs font-medium text-slate-400 transition-colors hover:bg-white/[0.06] hover:text-white"
            >
              Log out
            </button>
          )}
          {phase !== "record" && (
            <button
              onClick={reset}
              className="inline-flex items-center gap-2 rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-2 text-xs font-medium text-slate-400 transition-colors hover:bg-white/[0.06] hover:text-white"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Start over
            </button>
          )}
        </div>
      </header>

      {/* Main stage */}
      <main className="relative z-10 flex flex-1 flex-col items-center justify-center px-6 pb-4">
        {phase === "processing" ? (
          <ProcessingCard />
        ) : phase === "results" && result ? (
          <Results result={result} onReset={reset} />
        ) : phase === "error" ? (
          <div className="w-full max-w-xl animate-[fadeIn_0.5s_ease]">
            <div className="panel border-rose-400/20 p-6 text-center">
              <h2 className="text-lg font-semibold text-white">
                {error?.status === 422 ? "Let's try that again" : "Hmm, that didn't go through"}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">{error?.message}</p>
              <button
                onClick={reset}
                className="mt-5 inline-flex items-center gap-2 rounded-full border border-white/[0.08] bg-white/[0.03] px-5 py-2.5 text-sm font-medium text-slate-300 transition-colors hover:bg-white/[0.06] hover:text-white"
              >
                <ArrowLeft className="h-4 w-4" /> Back to the studio
              </button>
            </div>
          </div>
        ) : (
          <StudioRecorder onStop={analyze} onState={(p) => setRecording(p === "recording")} />
        )}
      </main>

      {/* Feature checklist footer */}
      {phase === "record" && (
        <footer className="relative z-10 px-6 pb-10 pt-4">
          <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-center gap-3">
            {FEATURES.map(({ icon: Icon, label }) => (
              <div
                key={label}
                className="group inline-flex items-center gap-2.5 rounded-full border border-white/[0.07] bg-white/[0.025] px-4 py-2.5 backdrop-blur-sm transition-colors hover:border-emerald-300/20 hover:bg-emerald-400/[0.04]"
              >
                <span
                  className={`grid h-6 w-6 place-items-center rounded-full transition-colors ${
                    recording
                      ? "bg-emerald-400/15 text-emerald-300"
                      : "bg-slate-800 text-slate-400"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                </span>
                <span className="text-xs font-medium text-slate-300">{label}</span>
                {recording && (
                  <span className="ml-0.5 flex gap-0.5" aria-hidden>
                    {[0, 1, 2].map((d) => (
                      <span
                        key={d}
                        className="h-1 w-1 rounded-full bg-emerald-400 animate-[blink_1s_ease-in-out_infinite]"
                        style={{ animationDelay: `${d * 0.18}s` }}
                      />
                    ))}
                  </span>
                )}
              </div>
            ))}
          </div>
        </footer>
      )}
    </div>
  );
}

export default function PracticePage() {
  return (
    <RequireAuth>
      <StudioInner />
    </RequireAuth>
  );
}
