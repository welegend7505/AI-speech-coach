"use client";

import { useEffect, useState } from "react";

const DEFAULT_MESSAGES = [
  "Listening closely…",
  "Counting filler words…",
  "Measuring your pace…",
  "Feeling out your pitch…",
  "Putting your feedback together…",
];

// Reassuring loader: rotating coach-voice messages instead of a bare spinner.
export default function LoadingState({ messages = DEFAULT_MESSAGES, title = "One moment", intervalMs = 2600 }) {
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setI((v) => (v + 1) % messages.length), intervalMs);
    return () => clearInterval(t);
  }, [messages.length, intervalMs]);
  return (
    <div className="flex flex-col items-center gap-3 py-10 text-center">
      <span className="h-9 w-9 rounded-full border-[3px] border-primary border-t-transparent animate-spin" />
      <p className="font-medium text-ink">{title}</p>
      <p key={i} className="text-ink-soft transition-opacity duration-500">{messages[i]}</p>
    </div>
  );
}
