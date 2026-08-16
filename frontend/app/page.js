"use client";

// Landing page: warm welcome + a clear way in.
import Link from "next/link";
import { Mic2, AudioLines, TrendingUp } from "lucide-react";
import Button from "@/components/Button";
import Card from "@/components/Card";
import { useAuth } from "@/components/AuthProvider";

const FEATURES = [
  { icon: Mic2, title: "Practice a speech", text: "Speak naturally for a minute. Your coach listens for pace, fillers, pauses and confidence — then talks it through with you." },
  { icon: AudioLines, title: "Master tricky words", text: "Break a word into syllables, hear the reference, and loop until you've nailed it twice in a row." },
  { icon: TrendingUp, title: "Watch yourself grow", text: "Every session lands on your dashboard — trends for pace, fillers and confidence over time." },
];

export default function Landing() {
  const { token } = useAuth();
  return (
    <main className="mx-auto max-w-4xl px-4 sm:px-6 py-14 sm:py-20 space-y-12 text-center">
      <section className="space-y-5">
        <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight">
          Become a calmer,<br className="sm:hidden" /> clearer speaker
        </h1>
        <p className="mx-auto max-w-xl text-ink-soft text-lg">
          A friendly AI coach for your practice speeches — private, on your laptop,
          and built to encourage rather than grade.
        </p>
        <div className="flex justify-center gap-3">
          <Link href={token ? "/practice" : "/signup"}>
            <Button size="lg">{token ? "Back to practicing" : "Get started — it's free"}</Button>
          </Link>
          {!token && (
            <Link href="/login">
              <Button size="lg" variant="secondary">I have an account</Button>
            </Link>
          )}
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3 text-left">
        {FEATURES.map(({ icon: Icon, title, text }) => (
          <Card key={title} className="p-5 space-y-2">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-primary-tint text-primary">
              <Icon size={20} />
            </span>
            <h2 className="font-medium">{title}</h2>
            <p className="text-sm text-ink-soft leading-relaxed">{text}</p>
          </Card>
        ))}
      </section>

      <p className="text-sm text-ink-soft">
        Runs on open-source AI — no paid APIs, your recordings never leave your machine.
      </p>
    </main>
  );
}
