// Circular 0-100 progress ring. Color shifts amber -> green with the score;
// never red (red is reserved for true system errors).
export default function ScoreCircle({ score = 0, label = "Confidence", size = 148 }) {
  const stroke = 12;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score));
  const color = pct >= 70 ? "var(--color-sprout)" : pct >= 40 ? "var(--color-honey)" : "var(--color-honey)";
  const ringColor = pct >= 70 ? "var(--color-sprout-tint)" : "var(--color-honey-tint)";
  const word = pct >= 70 ? "Strong" : pct >= 40 ? "Getting there" : "Room to grow";
  return (
    <div className="flex flex-col items-center gap-1.5">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90">
          <circle cx={size / 2} cy={size / 2} r={r} fill="none"
            stroke={ringColor} strokeWidth={stroke} />
          <circle cx={size / 2} cy={size / 2} r={r} fill="none"
            stroke={color} strokeWidth={stroke} strokeLinecap="round"
            strokeDasharray={c} strokeDashoffset={c * (1 - pct / 100)}
            style={{ transition: "stroke-dashoffset 0.9s ease" }} />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-4xl font-semibold" style={{ color }}>{pct}</span>
          <span className="text-xs text-ink-soft">{word}</span>
        </div>
      </div>
      <span className="text-sm font-medium text-ink-soft">{label}</span>
    </div>
  );
}
