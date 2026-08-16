// Stat pill: label + value (+ optional gentle hint like the ideal range).
// Tone: "neutral" | "good" | "work" - never red.
export default function MetricBadge({ label, value, hint, tone = "neutral" }) {
  const tones = {
    neutral: "bg-white border-sand text-ink",
    good: "bg-sprout-tint border-sprout/30 text-sprout",
    work: "bg-honey-tint border-honey/30 text-honey",
  };
  return (
    <div className={`inline-flex flex-col rounded-2xl border px-4 py-2.5 min-w-[7rem] ${tones[tone]}`}>
      <span className="text-xs uppercase tracking-wide text-ink-soft font-medium">{label}</span>
      <span className="text-xl font-semibold leading-tight">{value}</span>
      {hint && <span className="text-xs text-ink-soft mt-0.5">{hint}</span>}
    </div>
  );
}
