"use client";

// MediaRecorder-based recorder.
// States: idle -> recording (calm pulse + timer) -> reviewing (playback,
// re-record, confirm). Mic denial gets a friendly, non-judgy message.
// onConfirm(blob) hands the final recording to the parent page.

import { useCallback, useEffect, useRef, useState } from "react";
import { Mic, Square, RotateCcw, Check } from "lucide-react";
import Button from "./Button";
import Alert from "./Alert";
import { formatSeconds } from "@/lib/audio";

export default function Recorder({ onConfirm, label = "Your recording", compact = false }) {
  const [phase, setPhase] = useState("idle"); // idle | recording | reviewing
  const [seconds, setSeconds] = useState(0);
  const [denied, setDenied] = useState(false);
  const [unsupported, setUnsupported] = useState(false);
  const [reviewUrl, setReviewUrl] = useState(null);
  const blobRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const streamRef = useRef(null);

  const cleanup = useCallback(() => {
    if (timerRef.current) clearInterval(timerRef.current);
    if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  }, []);

  useEffect(() => cleanup, [cleanup]);

  const start = async () => {
    setDenied(false);
    if (typeof window === "undefined" || !window.MediaRecorder || !navigator.mediaDevices?.getUserMedia) {
      setUnsupported(true);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => e.data.size > 0 && chunksRef.current.push(e.data);
      rec.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: rec.mimeType || "audio/webm" });
        blobRef.current = blob;
        setReviewUrl(URL.createObjectURL(blob));
        cleanup();
        setPhase("reviewing");
      };
      recorderRef.current = rec;
      rec.start();
      setSeconds(0);
      timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
      setPhase("recording");
    } catch (err) {
      if (err?.name === "NotAllowedError" || err?.name === "SecurityError") setDenied(true);
      else if (err?.name === "NotFoundError") setDenied(true);
      else setDenied(true);
      cleanup();
      setPhase("idle");
    }
  };

  const stop = () => recorderRef.current?.state === "recording" && recorderRef.current.stop();

  const reset = () => {
    if (reviewUrl) URL.revokeObjectURL(reviewUrl);
    setReviewUrl(null);
    blobRef.current = null;
    setSeconds(0);
    setPhase("idle");
  };

  const confirm = () => {
    if (blobRef.current && onConfirm) onConfirm(blobRef.current);
  };

  return (
    <div className={`rounded-[var(--radius-card)] border border-sand bg-card ${compact ? "p-4" : "p-6"} flex flex-col items-center gap-4`}>
      {unsupported && (
        <Alert tone="error" title="This browser can't record">
          Your browser doesn&apos;t support audio recording. Chrome, Edge or Firefox on desktop work best.
        </Alert>
      )}
      {denied && (
        <Alert tone="warn" title="Microphone is off">
          No worries — it happens. Allow microphone access in your browser&apos;s address-bar
          settings, then tap retry.
        </Alert>
      )}

      {phase === "idle" && (
        <>
          <p className="text-ink-soft text-sm text-center max-w-xs">
            When you&apos;re ready, tap the mic and speak naturally. A minute is plenty.
          </p>
          <button onClick={start} aria-label="Start recording"
            className="flex h-20 w-20 items-center justify-center rounded-full bg-primary text-white
                       shadow-md hover:bg-primary-deep transition-colors">
            <Mic size={30} />
          </button>
        </>
      )}

      {phase === "recording" && (
        <>
          <div className="flex items-center gap-3">
            <span className="h-3.5 w-3.5 rounded-full bg-ember animate-calm-pulse" />
            <span className="text-lg font-medium tabular-nums">{formatSeconds(seconds)}</span>
          </div>
          <p className="text-ink-soft text-sm">Take your time — pause whenever you need.</p>
          <Button variant="secondary" onClick={stop}>
            <Square size={15} /> Stop recording
          </Button>
        </>
      )}

      {phase === "reviewing" && (
        <>
          <p className="font-medium">{label} · {formatSeconds(seconds)}</p>
          {reviewUrl && <audio controls src={reviewUrl} className="w-full max-w-md" />}
          <div className="flex gap-3">
            <Button variant="secondary" onClick={reset}>
              <RotateCcw size={15} /> Record again
            </Button>
            <Button onClick={confirm}>
              <Check size={15} /> Use this recording
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
