"use client";

// Primary / secondary / ghost button, with optional loading state.
export default function Button({
  children, onClick, type = "button", variant = "primary",
  size = "md", loading = false, disabled = false, className = "",
}) {
  const base = "inline-flex items-center justify-center gap-2 rounded-full font-medium "
    + "transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 "
    + "disabled:opacity-50 disabled:cursor-not-allowed";
  const sizes = { sm: "px-4 py-1.5 text-sm", md: "px-5 py-2.5 text-sm", lg: "px-7 py-3 text-base" };
  const variants = {
    primary: "bg-primary text-white hover:bg-primary-deep",
    secondary: "bg-white text-primary border border-primary/40 hover:bg-primary-tint",
    ghost: "text-primary hover:bg-primary-tint",
  };
  return (
    <button type={type} onClick={onClick} disabled={disabled || loading}
      className={`${base} ${sizes[size]} ${variants[variant]} ${className}`}>
      {loading && (
        <span className="h-4 w-4 rounded-full border-2 border-current border-t-transparent animate-spin" />
      )}
      {children}
    </button>
  );
}
