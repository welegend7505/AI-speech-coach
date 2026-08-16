// Warm rounded card - the base surface for every panel in the app.
export default function Card({ children, className = "", onClick }) {
  return (
    <div onClick={onClick}
      className={`bg-card border border-sand rounded-[var(--radius-card)] shadow-sm ${className}`}>
      {children}
    </div>
  );
}
