// Renders the Finance Copilot mark. Uses the transparent variants so the mark
// sits cleanly on either light or dark surfaces.
export default function Logo({ variant = "dark", showWordmark = true, className = "" }) {
  const src = variant === "light" ? "/logo-light.png" : "/logo-dark.png";
  return (
    <div className={`flex items-center gap-2.5 ${className}`}>
      <img src={src} alt="Finance Copilot" className="h-7 w-7 object-contain" />
      {showWordmark && (
        <span
          className={`text-[15px] font-600 tracking-tight ${
            variant === "light" ? "text-white" : "text-ink"
          }`}
          style={{ fontWeight: 600 }}
        >
          Finance Copilot
        </span>
      )}
    </div>
  );
}
