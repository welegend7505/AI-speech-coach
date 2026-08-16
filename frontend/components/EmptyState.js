import { Sparkles } from "lucide-react";

// Friendly empty state with optional CTA - encourages the first action.
export default function EmptyState({ title, children, action }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-[var(--radius-card)]
                    border border-dashed border-sand bg-card/60 px-8 py-12 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-tint text-primary">
        <Sparkles size={22} />
      </span>
      <p className="font-medium text-lg">{title}</p>
      {children && <p className="max-w-sm text-ink-soft">{children}</p>}
      {action}
    </div>
  );
}
