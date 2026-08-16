"use client";

// Simple top navigation: Practice / Pronunciation / Dashboard + Log out.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Mic2, AudioLines, TrendingUp, LogOut, Speech } from "lucide-react";
import { useAuth } from "./AuthProvider";

const LINKS = [
  { href: "/practice", label: "Practice", icon: Mic2 },
  { href: "/pronunciation", label: "Pronunciation", icon: AudioLines },
  { href: "/dashboard", label: "Dashboard", icon: TrendingUp },
];

export default function TopNav() {
  const pathname = usePathname();
  const { session, signOut, devMode } = useAuth();

  return (
    <header className="border-b border-sand bg-card/80 backdrop-blur sticky top-0 z-10">
      <nav className="mx-auto flex max-w-4xl items-center gap-1 px-4 sm:px-6 py-2.5">
        <Link href="/" className="mr-2 flex items-center gap-2 font-semibold text-primary">
          <Speech size={20} /> Speech Coach
        </Link>
        <div className="flex flex-1 items-center gap-1 overflow-x-auto">
          {LINKS.map(({ href, label, icon: Icon }) => {
            const active = pathname.startsWith(href);
            return (
              <Link key={href} href={href}
                className={`flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm whitespace-nowrap
                  ${active ? "bg-primary-tint text-primary font-medium" : "text-ink-soft hover:bg-primary-tint/50"}`}>
                <Icon size={15} /> {label}
              </Link>
            );
          })}
        </div>
        {session && !devMode && (
          <button onClick={signOut}
            className="flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm text-ink-soft hover:bg-ember-tint hover:text-ember">
            <LogOut size={15} /> Log out
          </button>
        )}
      </nav>
    </header>
  );
}
