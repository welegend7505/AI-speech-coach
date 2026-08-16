"use client";

// Phase F5 - word practice with the Phase 7B mastery loop:
// pick a word -> breakdown + reference audio -> record attempts ->
// gentle retry (1-2), escalated help (3+), confirm (streak 1), master (streak 2).
import { useState } from "react";
import { Lightbulb, PartyPopper, RefreshCw, Volume2, Turtle } from "lucide-react";
import Card from "@/components/Card";
import Button from "@/components/Button";
import Alert from "@/components/Alert";
import Recorder from "@/components/Recorder";
import RequireAuth from "@/components/RequireAuth";
import TopNav from "@/components/TopNav";
import { useAuth } from "@/components/AuthProvider";
import { apiPost, audioUrl } from "@/lib/apiClient";
import { blobToFile } from "@/lib/audio";

const SUGGESTIONS = ["schedule", "pronunciation", "comfortable", "develop", "literally"];

function Syllables({ breakdown }) {
  if (!breakdown) return null;
  const primary = breakdown.primary_stress_syllable;
  return (
    <div className="flex flex-wrap items-center justify-center gap-2">
      {breakdown.syllable_groups.map((group, i) => {
        const stressed = i + 1 === primary;
        return (
          <span key={i}
            className={`rounded-xl px-3 py-1.5 font-mono text-sm border
              ${stressed ? "bg-primary-tint border-primary text-primary font-semibold" : "bg-white border-sand text-ink-soft"}`}>
            {group}{stressed && " •"}
          </span>
        );
      })}
    </div>
  );
}

function PronunciationInner() {
  const { token } = useAuth();
  const [wordInput, setWordInput] = useState("");
  const [word, setWord] = useState(null);   // {word, in_cmu, breakdown, reference_audio}
  const [loop, setLoop] = useState(null);   // 7B loop state from last attempt
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const pickWord = async (raw) => {
    const w = raw.trim();
    if (!w) return;
    setBusy(true);
    setError(null);
    setLoop(null);
    try {
      const fd = new FormData();
      fd.append("word", w);
      const data = await apiPost("/pronounce", { formData: fd, token });
      setWord(data);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const submitAttempt = async (blob) => {
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("word", word.word);
      fd.append("attempt", blobToFile(blob, "attempt"));
      const data = await apiPost("/pronounce", { formData: fd, token });
      setWord((prev) => ({ ...prev, reference_audio: data.reference_audio }));
      setLoop(data.loop);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const reset = () => { setWord(null); setLoop(null); setWordInput(""); setError(null); };

  const mastered = loop?.is_mastered;
  const streak = loop?.consecutive_correct_count ?? 0;

  return (
    <main className="mx-auto max-w-2xl px-4 sm:px-6 py-8 space-y-6">
      <header className="text-center sm:text-left">
        <h1 className="text-2xl font-semibold">Practice a word</h1>
        <p className="text-ink-soft">Pick a tricky word — small wins, one syllable at a time.</p>
      </header>

      {error && <Alert tone="error" title="That didn't go through" onRetry={() => setError(null)}>{error.message}</Alert>}

      {!word && (
        <Card className="p-6 space-y-4">
          <form onSubmit={(e) => { e.preventDefault(); pickWord(wordInput); }}
            className="flex gap-2">
            <input value={wordInput} onChange={(e) => setWordInput(e.target.value)}
              placeholder="Type a word to practice…"
              className="flex-1 rounded-xl border border-sand bg-white px-4 py-2.5
                         focus:outline-none focus:ring-2 focus:ring-primary/50" />
            <Button type="submit" loading={busy}>Start</Button>
          </form>
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((w) => (
              <button key={w} onClick={() => pickWord(w)}
                className="rounded-full border border-sand bg-white px-3.5 py-1.5 text-sm
                           text-ink-soft hover:border-primary hover:text-primary">
                {w}
              </button>
            ))}
          </div>
        </Card>
      )}

      {word && (
        <div className="space-y-6">
          <Card className="p-6 space-y-4">
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <h2 className="text-xl font-semibold capitalize">{word.word}</h2>
              {/* streak dots toward mastery (2 consecutive correct) */}
              <div className="flex items-center gap-1.5" title="consecutive correct">
                {[0, 1].map((i) => (
                  <span key={i}
                    className={`h-2.5 w-2.5 rounded-full ${i < streak ? "bg-sprout" : "bg-sand"}`} />
                ))}
                {loop && <span className="text-xs text-ink-soft ml-1">attempt {loop.attempt_number}</span>}
              </div>
            </div>

            {word.in_cmu ? (
              <>
                <p className="text-sm text-ink-soft text-center">
                  {word.breakdown.syllable_count} syllables — the <span className="text-primary font-medium">•</span> mark is the stressed one
                </p>
                <Syllables breakdown={word.breakdown} />
              </>
            ) : (
              <Alert tone="info" title="No dictionary breakdown">
                This word isn&apos;t in the pronunciation dictionary — but you can still
                practice it with the reference audio.
              </Alert>
            )}

            {word.reference_audio && (
              <div className="flex items-center justify-center gap-2 text-sm text-ink-soft">
                <Volume2 size={16} /> hear it:
                <audio key={word.reference_audio} controls
                  src={audioUrl(word.reference_audio)} className="h-9" preload="none" />
              </div>
            )}
          </Card>

          {mastered ? (
            <Card className="p-8 border-sprout/40 bg-sprout-tint text-center space-y-3">
              <PartyPopper size={36} className="mx-auto text-sprout" />
              <p className="text-lg font-semibold text-sprout">Mastered!</p>
              <p className="text-ink">{loop.message}</p>
              <Button variant="secondary" onClick={reset}>
                <RefreshCw size={15} /> Pick a new word
              </Button>
            </Card>
          ) : (
            <>
              {loop && loop.audio_to_play && loop.attempt_number >= 3 && !loop.is_correct && (
                <Card className="p-5 border-honey/30 bg-honey-tint/60 space-y-2">
                  <div className="flex items-center gap-2 font-medium text-honey">
                    <Lightbulb size={17} /> Let&apos;s slow it down
                  </div>
                  <p className="text-sm text-ink">{loop.message}</p>
                  <div className="flex items-center gap-2 text-sm text-ink-soft">
                    <Turtle size={16} /> slowed reference:
                    <audio controls src={audioUrl(loop.audio_to_play)} className="h-9" preload="none" />
                  </div>
                </Card>
              )}
              {loop && !loop.is_correct && loop.attempt_number < 3 && (
                <Alert tone="info">{loop.message}</Alert>
              )}
              {loop && loop.is_correct && !mastered && (
                <Alert tone="success" title="Nice">{loop.message}</Alert>
              )}
              {/* key remounts the recorder after every attempt so it always
                  comes back fresh (idle) instead of replaying the last clip */}
              <Recorder key={loop?.attempt_number ?? 0} compact
                label="Your attempt" onConfirm={submitAttempt} />
            </>
          )}
        </div>
      )}
    </main>
  );
}

export default function PronunciationPage() {
  return (
    <RequireAuth>
      <TopNav />
      <PronunciationInner />
    </RequireAuth>
  );
}
