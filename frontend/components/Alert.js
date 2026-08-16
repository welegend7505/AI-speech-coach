// Inline toast/alert. Tones: success (green), warn (amber), error (ember -
// reserved for true system errors, never for speech feedback).
export default function Alert({ tone = "info", title, children, onRetry }) {
  const tones = {
    success: { box: "bg-sprout-tint border-sprout/40 text-sprout", icon: "✓" },
    warn: { box: "bg-honey-tint border-honey/40 text-honey", icon: "!" },
    error: { box: "bg-ember-tint border-ember/40 text-ember", icon: "✕" },
    info: { box: "bg-primary-tint border-primary/30 text-primary", icon: "i" },
  };
  const t = tones[tone];
  return (
    <div role="alert" className={`flex items-start gap-3 rounded-2xl border px-4 py-3 ${t.box}`}>
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center
                       rounded-full border border-current text-xs font-bold">{t.icon}</span>
      <div className="text-sm">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className="opacity-90">{children}</div>}
        {onRetry && (
          <button onClick={onRetry} className="mt-1.5 font-semibold underline underline-offset-2">
            Try again
          </button>
        )}
      </div>
    </div>
  );
}
