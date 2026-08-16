"use client";

// Client-side route guard for /practice, /pronunciation, /dashboard.
// Shows a calm loading state while the session resolves, then either renders
// the page or redirects to /login (hackathon-appropriate: no middleware/SSR
// session plumbing, just a client check).
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "./AuthProvider";
import LoadingState from "./LoadingState";

export default function RequireAuth({ children }) {
  const { token, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !token) router.replace("/login");
  }, [loading, token, router]);

  if (loading) {
    return <main className="mx-auto max-w-2xl px-6 py-16">
      <LoadingState title="Checking you&apos;re signed in" messages={["Almost there…"]} />
    </main>;
  }
  if (!token) return null; // redirect in flight
  return children;
}
