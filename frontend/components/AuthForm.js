"use client";

// Shared email/password form for /login and /signup.
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { supabase } from "@/lib/supabase";
import Button from "./Button";
import Card from "./Card";
import Alert from "./Alert";

export default function AuthForm({ mode }) {
  const router = useRouter();
  const isSignup = mode === "signup";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [needConfirm, setNeedConfirm] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNeedConfirm(false);
    try {
      const { data, error } = isSignup
        ? await supabase.auth.signUp({ email, password })
        : await supabase.auth.signInWithPassword({ email, password });
      if (error) throw error;
      if (isSignup && !data.session) {
        setNeedConfirm(true); // project has email confirmation on
      } else {
        router.push("/practice");
        router.refresh();
      }
    } catch (err) {
      setError(err.message === "Invalid login credentials"
        ? "That email and password don't match — try again or sign up first."
        : err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-[70vh] max-w-md flex-col justify-center px-6 py-10">
      <Card className="p-8 space-y-5">
        <div className="text-center space-y-1">
          <h1 className="text-2xl font-semibold">
            {isSignup ? "Welcome aboard" : "Welcome back"}
          </h1>
          <p className="text-ink-soft text-sm">
            {isSignup
              ? "A minute to sign up — then your first practice speech."
              : "Ready for another round of practice?"}
          </p>
        </div>

        {error && <Alert tone="warn" title="Hmm">{error}</Alert>}
        {needConfirm && (
          <Alert tone="info" title="One more step">
            We sent you a confirmation email — tap the link inside, then log in here.
          </Alert>
        )}

        <form onSubmit={submit} className="space-y-4">
          <label className="block space-y-1">
            <span className="text-sm font-medium text-ink-soft">Email</span>
            <input type="email" required value={email} autoComplete="email"
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-sand bg-white px-4 py-2.5 text-ink
                         focus:outline-none focus:ring-2 focus:ring-primary/50"
              placeholder="you@example.com" />
          </label>
          <label className="block space-y-1">
            <span className="text-sm font-medium text-ink-soft">Password</span>
            <input type="password" required minLength={6} value={password}
              autoComplete={isSignup ? "new-password" : "current-password"}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-sand bg-white px-4 py-2.5 text-ink
                         focus:outline-none focus:ring-2 focus:ring-primary/50"
              placeholder="at least 6 characters" />
          </label>
          <Button type="submit" loading={busy} className="w-full">
            {isSignup ? "Create my account" : "Log in"}
          </Button>
        </form>

        <p className="text-center text-sm text-ink-soft">
          {isSignup ? "Already have an account? " : "New here? "}
          <Link href={isSignup ? "/login" : "/signup"}
            className="font-medium text-primary underline underline-offset-2">
            {isSignup ? "Log in" : "Create one free"}
          </Link>
        </p>
      </Card>
    </main>
  );
}
