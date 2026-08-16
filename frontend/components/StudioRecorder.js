"use client";

// Vocalis studio mic stage (pixel-perfect design), wired for real:
// MediaRecorder captures audio, an AnalyserNode drives the live waveform —
// every bar you see is actual mic input, nothing simulated.
// idle -> recording; stop hands the blob to onStop(blob).

import { useCallback, useEffect, useRef, useState } from "react";
import { Mic, Pause } from "lucide-react";

const BAR_COUNT = 48;

function formatTime(totalSeconds) {
  const m = Math.floor(totalSeconds / 60).toString().padStart(2, "0");
  const s = Math.floor(totalSeconds % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}

export default function StudioRecorder({ onStop, onState }) {
  const [phase, setPhase] = useState("idle"); // idle | recording
  const [seconds, setSeconds] = useState(0);
  const [denied, setDenied] = useState(false);
  const [unsupported, setUnsupported] = useState(false);
  const [levels, setLevels] = useState(() =>
    Array.from({ length: BAR_COUNT }, () => 0.12)
  );

  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const timerRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);

  const isRecording = phase === "recording";

  const setPhaseBoth = (p) => {
    setPhase(p);
    onState?.(p);
  };

  const teardownAudio = useCallback(() => {
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
  }, []);

  const cleanup = useCallback(() => {
    if (timerRef.current) clearInterval(timerRef.current);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    teardownAudio();
  }, [teardownAudio]);

  useEffect(() => cleanup, [cleanup]);

  /* ── Live waveform — real analyser data while recording, ease-down at rest ── */
  useEffect(() => {
    let raf = 0;
    if (phase !== "recording") {
      // ease bars down to a calm resting line
      let frame = 0;
      const settle = () => {
        setLevels((prev) => prev.map((v) => v + (0.1 - v) * 0.15));
        frame++;
        if (frame < 40) raf = requestAnimationFrame(settle);
      };
      raf = requestAnimationFrame(settle);
      return () => cancelAnimationFrame(raf);
    }

    const tick = () => {
      const analyser = analyserRef.current;
      if (!analyser) return;
      const freq = new Uint8Array(analyser.frequencyBinCount);
      analyser.getByteFrequencyData(freq);
      // voice lives in the lower part of the spectrum — only bucket that range
      const usable = Math.floor(freq.length * 0.6);
      setLevels((prev) =>
        prev.map((_, i) => {
          const lo = Math.floor((i / BAR_COUNT) * usable);
          const hi = Math.max(lo + 1, Math.floor(((i + 1) / BAR_COUNT) * usable));
          let sum = 0;
          for (let j = lo; j < hi; j++) sum += freq[j];
          const v = sum / (hi - lo) / 255;
          return Math.max(0.08, Math.min(1, v * 1.9));
        })
      );
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [phase]);

  const start = async () => {
    setDenied(false);
    if (
      typeof window === "undefined" ||
      !window.MediaRecorder ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      setUnsupported(true);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      // waveform feed from the live mic
      const Ctx = window.AudioContext || window.webkitAudioContext;
      const ctx = new Ctx();
      audioCtxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 1024;
      analyser.smoothingTimeConstant = 0.75;
      src.connect(analyser); // not connected to destination — no feedback
      analyserRef.current = analyser;
      if (ctx.state === "suspended") ctx.resume();

      chunksRef.current = [];
      const rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => e.data.size > 0 && chunksRef.current.push(e.data);
      rec.onstop = () => {
        cleanup();
        const blob = new Blob(chunksRef.current, {
          type: rec.mimeType || "audio/webm",
        });
        setPhaseBoth("idle");
        onStop?.(blob);
      };
      recorderRef.current = rec;
      rec.start();
      setSeconds(0);
      timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
      setPhaseBoth("recording");
    } catch {
      setDenied(true);
      cleanup();
      setPhaseBoth("idle");
    }
  };

  const stop = () => {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  };

  return (
    <div className="flex w-full max-w-2xl flex-col items-center animate-[fadeIn_0.5s_ease]">
      {/* Status label */}
      <div className="mb-10 flex items-center gap-2.5 text-xs font-medium uppercase tracking-[0.24em]">
        <span className={`relative flex h-2 w-2 ${isRecording ? "" : "opacity-60"}`}>
          {isRecording && (
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-rose-400 opacity-75" />
          )}
          <span
            className={`relative inline-flex h-2 w-2 rounded-full ${
              isRecording ? "bg-rose-400" : "bg-emerald-400"
            }`}
          />
        </span>
        <span className={isRecording ? "text-rose-300" : "text-emerald-300"}>
          {isRecording ? "Recording" : "Ready to record"}
        </span>
      </div>

      {/* Timer */}
      <p className="mb-10 font-mono text-6xl font-light tracking-tight text-white tabular-nums sm:text-7xl">
        {formatTime(seconds)}
      </p>

      {/* Mic node with layered halo */}
      <div className="relative mb-14 grid place-items-center">
        <span
          className={`absolute rounded-full border border-emerald-400/20 transition-all duration-700 ${
            isRecording ? "h-56 w-56 animate-[haloPulse_2.4s_ease-out_infinite]" : "h-48 w-48"
          }`}
        />
        <span
          className={`absolute rounded-full border transition-all duration-700 ${
            isRecording
              ? "h-44 w-44 border-emerald-400/30 animate-[haloPulse_2.4s_ease-out_infinite_0.4s]"
              : "h-40 w-40 border-emerald-400/20"
          }`}
        />
        <span
          className={`absolute rounded-full transition-all duration-700 ${
            isRecording
              ? "h-36 w-36 bg-emerald-400/10 animate-[haloPulse_2.4s_ease-out_infinite_0.8s]"
              : "h-32 w-32 bg-emerald-400/5"
          }`}
        />

        {/* Button */}
        <button
          onClick={isRecording ? stop : start}
          aria-label={isRecording ? "Stop and analyze" : "Start recording"}
          className={`group relative grid h-28 w-28 place-items-center rounded-full shadow-2xl transition-all duration-500 hover:scale-[1.04] active:scale-95 ${
            isRecording
              ? "bg-gradient-to-br from-rose-400 to-rose-600 shadow-rose-950/40"
              : "bg-gradient-to-br from-emerald-300 to-emerald-500 shadow-emerald-950/40"
          }`}
        >
          {isRecording ? (
            <Pause className="h-10 w-10 fill-white text-white" />
          ) : (
            <Mic className="h-11 w-11 text-emerald-950" />
          )}
        </button>
      </div>

      {/* Waveform */}
      <div
        className="flex h-24 items-center justify-center gap-[3px] sm:gap-1"
        aria-hidden
      >
        {levels.map((v, i) => (
          <div
            key={i}
            className={`w-1 rounded-full transition-colors duration-500 sm:w-1.5 ${
              isRecording ? "bg-gradient-to-t from-emerald-500/40 to-emerald-300" : "bg-slate-700"
            }`}
            style={{
              height: `${Math.max(6, v * 96)}px`,
              transition: "height 90ms ease-out",
            }}
          />
        ))}
      </div>

      {/* Hint / mic problems */}
      {unsupported ? (
        <p className="mt-8 max-w-md text-center text-sm text-amber-300/90">
          This browser can&apos;t record audio. Chrome, Edge or Firefox on desktop work best.
        </p>
      ) : denied ? (
        <p className="mt-8 max-w-md text-center text-sm text-amber-300/90">
          Microphone is blocked — allow access in your browser&apos;s address-bar settings,
          then tap the mic again.
        </p>
      ) : (
        <p className="mt-8 text-center text-sm text-slate-500">
          {isRecording
            ? "Speak naturally — tap the button when you're done."
            : "Tap the microphone to begin your practice session."}
        </p>
      )}
    </div>
  );
}
