"use client";

// TEMPORARY Phase F1 review page - renders every shared component together.
import Button from "@/components/Button";
import Card from "@/components/Card";
import ScoreCircle from "@/components/ScoreCircle";
import MetricBadge from "@/components/MetricBadge";
import LoadingState from "@/components/LoadingState";
import EmptyState from "@/components/EmptyState";
import Alert from "@/components/Alert";

export default function DesignPreview() {
  return (
    <main className="mx-auto max-w-3xl px-6 py-10 space-y-8">
      <header>
        <h1 className="text-2xl font-semibold">Design preview</h1>
        <p className="text-ink-soft">Calm, warm, encouraging — every shared component.</p>
      </header>

      <section className="space-y-3">
        <h2 className="font-medium text-ink-soft uppercase text-xs tracking-wide">Buttons</h2>
        <div className="flex flex-wrap gap-3 items-center">
          <Button>Get started</Button>
          <Button variant="secondary">Practice a word</Button>
          <Button variant="ghost">Maybe later</Button>
          <Button loading>Analyzing…</Button>
          <Button disabled>Disabled</Button>
          <Button size="lg">Large CTA</Button>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="font-medium text-ink-soft uppercase text-xs tracking-wide">Score circle</h2>
        <div className="flex flex-wrap gap-8">
          <ScoreCircle score={84} />
          <ScoreCircle score={62} />
          <ScoreCircle score={28} />
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="font-medium text-ink-soft uppercase text-xs tracking-wide">Metric badges</h2>
        <div className="flex flex-wrap gap-3">
          <MetricBadge label="Pace" value="132 wpm" hint="ideal 120–150" tone="good" />
          <MetricBadge label="Filler words" value="3" tone="work" />
          <MetricBadge label="Pauses" value="5" />
          <MetricBadge label="Pitch variety" value="0.18" />
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="font-medium text-ink-soft uppercase text-xs tracking-wide">Card — the feedback payoff</h2>
        <Card className="p-6">
          <p className="text-sm font-medium text-primary mb-1">Your coach says</p>
          <p className="leading-relaxed">
            Nice work — your opening had real energy and your pace sat right in the
            comfortable range. Let&apos;s smooth out the middle: two &quot;um&quot;s crept in
            there, and a short silent pause works better. You&apos;re getting better every run.
          </p>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="font-medium text-ink-soft uppercase text-xs tracking-wide">Alerts</h2>
        <Alert tone="success" title="Saved">Your practice session is on your dashboard now.</Alert>
        <Alert tone="warn" title="Needs a little work">No speech detected in that recording — hold the button and speak for a few seconds.</Alert>
        <Alert tone="error" title="Connection problem" onRetry={() => {}}>Couldn&apos;t reach the coach.</Alert>
      </section>

      <section className="space-y-3">
        <h2 className="font-medium text-ink-soft uppercase text-xs tracking-wide">Loading &amp; empty</h2>
        <Card className="p-6"><LoadingState /></Card>
        <EmptyState title="No practice sessions yet">
          Your first speech is the hardest — after that, growth charts live here.
        </EmptyState>
      </section>
    </main>
  );
}
