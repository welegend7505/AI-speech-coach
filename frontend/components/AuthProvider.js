"use client";

// Auth context: session from Supabase, token for backend calls, signOut.
//
// DEV_MODE (testing bypass): when NEXT_PUBLIC_DEV_MODE=true the app skips
// Supabase entirely - no login, no session, no network auth calls. Every
// request carries the dev token, and the backend (DEV_AUTH_BYPASS=1) treats
// it as the shared demo user. Set both flags off to restore real auth.
import { createContext, useContext, useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";

const AuthContext = createContext(null);

const DEV_MODE = process.env.NEXT_PUBLIC_DEV_MODE === "true";
const DEV_TOKEN = "dev-session-token";

export function AuthProvider({ children }) {
  const [session, setSession] = useState(DEV_MODE ? { dev: true } : null);
  const [loading, setLoading] = useState(!DEV_MODE);

  useEffect(() => {
    if (DEV_MODE) return; // bypass: nothing to check
    let cancelled = false;
    (async () => {
      const { data } = await supabase.auth.getSession();
      if (!cancelled) { setSession(data.session); setLoading(false); }
    })();
    const { data: sub } = supabase.auth.onAuthStateChange((_e, s) => setSession(s));
    return () => { cancelled = true; sub.subscription.unsubscribe(); };
  }, []);

  const value = DEV_MODE
    ? {
        session, // truthy so guards pass
        user: null,
        userId: "demo",
        token: DEV_TOKEN,
        loading: false,
        devMode: true,
        signOut: () => {},
      }
    : {
        session,
        user: session?.user ?? null,
        userId: session?.user?.id ?? null,
        token: session?.access_token ?? null,
        loading,
        devMode: false,
        signOut: () => supabase.auth.signOut(),
      };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
