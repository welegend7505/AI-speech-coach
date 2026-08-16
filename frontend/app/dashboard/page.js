"use client";

// Phase F6 - growth dashboard: three single-series trend charts (Recharts)
// + pronunciation mastery list. Chart hues validated against the card surface
// (teal #009382, honey #b45309); text stays in ink tokens, never series colors.
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, TrendingUp, RotateCcw } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer }
  from "recharts";
import Card from "@/components/Card";
import Button from "@/components/Button";
import EmptyState from "@/components/EmptyState";
import LoadingState from "@/components/LoadingState";
import Alert from "@/components/Alert";
import RequireAuth from "@/components/RequireAuth";
import TopNav from "@/components/TopNav";
import { useAuth } from "@/components/AuthProvider";
import { apiGet } from "@/lib/apiClient";

const INK_SOFT = "var(--color-ink-soft)";
const GRID = "var(--color-sand)";
const TEAL = "#009382";
const HONEY = "#b45309";

const dayOf = (iso) => new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });

function TrendChart({ title, color, dataKey, data, unit = "" }) {
  if (data.length < 2) {
    return (
      <Card className="p-5">
        <h3 className="font-medium mb-2">{title}</h3>
        <p className="text-sm text-ink-soft">
          {data.length === 1
            ? `One session so far: ${data[0][dataKey]}${unit}. Practice twice more and your trend line appears here.`
            : "No data yet."}
        </p>
      </Card>
    );
  }
  const last = data[data.length - 1];
  return (
    <Card className="p-5">
      <div className="flex items-baseline justify-between mb-2">
        <h3 className="font-medium">{title}</h3>
        {/* selective direct label: latest value only, in ink (not series color) */}
        <span className="text-sm text-ink-soft">
          latest <span className="font-semibold text-ink">{last[dataKey]}{unit}</span>
        </span>
      </div>
      <div className="h-40">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={GRID} strokeWidth={1} vertical={false} />
            <XAxis dataKey="day" tick={{ fontSize: 11, fill: INK_SOFT }}
              tickLine={false} axisLine={{ stroke: GRID }} />
            <YAxis tick={{ fontSize: 11, fill: INK_SOFT }} tickLine={false}
              axisLine={false} width={38} domain={["auto", "auto"]}
              allowDecimals={false} />
            <Tooltip contentStyle={{ borderRadius: 12, border: `1px solid ${GRID}`,
              background: "white", fontSize: 13 }}
              labelStyle={{ color: INK_SOFT }} formatter={(v) => [`${v}${unit}`, title]} />
            <Line type="monotone" dataKey={dataKey} stroke={color} strokeWidth={2}
              dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: "white" }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

// Same mastery rule as Phase 7B: trailing streak of >= 2 correct attempts.
function masteryByWord(attempts) {
  const byWord = {};
  for (const a of attempts) { // newest first from the API
    if (!(a.word in byWord)) byWord[a.word] = { word: a.word, streak: 0, total: 0, done: false };
    const w = byWord[a.word];
    w.total += 1;
    if (a.is_correct) w.streak += 1;
    else w.streak = 0;
    if (!w.done && w.streak >= 2) w.done = true;
  }
  return Object.values(byWord).sort((a, b) => b.total - a.total);
}

function DashboardInner() {
  const { token } = useAuth();
  const [sessions, setSessions] = useState(null);
  const [attempts, setAttempts] = useState(null);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const [s, p] = await Promise.all([
          apiGet("/history?limit=50", token),
          apiGet("/pronunciation-history?limit=100", token),
        ]);
        if (!alive) return;
        setSessions(s.sessions);
        setAttempts(p.attempts);
        setError(null);
      } catch (err) {
        if (alive) setError(err);
      }
    })();
    return () => { alive = false; };
  }, [token, reloadKey]);

  if (error) {
    return (
      <main className="mx-auto max-w-4xl px-6 py-10 space-y-4">
        <Alert tone="error" title="Couldn't load your history"
          onRetry={() => setReloadKey((k) => k + 1)}>{error.message}</Alert>
      </main>
    );
  }
  if (!sessions || !attempts) {
    return <main className="mx-auto max-w-2xl px-6 py-16">
      <LoadingState title="Gathering your progress"
        messages={["Fetching your sessions…", "Counting your wins…"]} />
    </main>;
  }

  const empty = sessions.length === 0 && attempts.length === 0;
  const chartData = sessions.map((s) => ({ day: dayOf(s.date), wpm: s.wpm,
    fillers: s.filler_count, confidence: s.confidence_score }));
  const words = masteryByWord(attempts);

  return (
    <main className="mx-auto max-w-4xl px-4 sm:px-6 py-8 space-y-6">
      <header className="flex items-end justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Your growth</h1>
          <p className="text-ink-soft">Every practice session, adding up.</p>
        </div>
        <Button variant="ghost" onClick={() => setReloadKey((k) => k + 1)}>
          <RotateCcw size={15} /> Refresh
        </Button>
      </header>

      {empty ? (
        <EmptyState title="Your growth story starts with one speech"
          action={<Link href="/practice"><Button size="lg">Record your first speech</Button></Link>}>
          Practice a speech or a word, and your trends will light up here.
        </EmptyState>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <TrendChart title="Pace (wpm)" color={TEAL} dataKey="wpm" data={chartData} unit=" wpm" />
            <TrendChart title="Filler words" color={HONEY} dataKey="fillers" data={chartData} />
            <TrendChart title="Confidence" color={TEAL} dataKey="confidence" data={chartData} />
          </div>

          <Card className="p-5 space-y-3">
            <div className="flex items-center gap-2">
              <TrendingUp size={17} className="text-primary" />
              <h3 className="font-medium">Words you&apos;re practicing</h3>
            </div>
            {words.length === 0 ? (
              <p className="text-sm text-ink-soft">
                No word practice yet — <Link href="/pronunciation" className="text-primary underline underline-offset-2">try one</Link>.
              </p>
            ) : (
              <ul className="flex flex-wrap gap-2">
                {words.map((w) => (
                  <li key={w.word}
                    className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm
                      ${w.done ? "border-sprout/40 bg-sprout-tint text-sprout" : "border-honey/30 bg-honey-tint text-honey"}`}>
                    {w.done && <CheckCircle2 size={14} />}
                    <span className="font-medium">{w.word}</span>
                    <span className="opacity-80">{w.done ? "mastered" : `in practice · ${w.total} tries`}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {sessions.length > 0 && (
            <Card className="p-5 space-y-2">
              <h3 className="font-medium">Session log</h3>
              <ul className="divide-y divide-sand text-sm">
                {sessions.map((s, i) => (
                  <li key={i} className="flex items-center justify-between py-2 gap-2">
                    <span className="text-ink-soft">{new Date(s.date).toLocaleString()}</span>
                    <span className="flex gap-3 sm:gap-5 tabular-nums">
                      <span>{s.wpm} wpm</span>
                      <span>{s.filler_count} {s.filler_count === 1 ? "filler" : "fillers"}</span>
                      <span className="font-medium">{s.confidence_score}/100</span>
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </main>
  );
}

export default function DashboardPage() {
  return (
    <RequireAuth>
      <TopNav />
      <DashboardInner />
    </RequireAuth>
  );
}
