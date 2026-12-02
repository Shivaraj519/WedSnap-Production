import { Link } from "react-router-dom";

export function ArchMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <path d="M5 28V15a11 11 0 0 1 22 0v13Z" fill="#c8753d" />
      <path d="M11 28V16a5 5 0 0 1 10 0v12Z" fill="#f8f4ed" />
    </svg>
  );
}

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <Link to="/" className="inline-flex items-center gap-2.5" aria-label="WedSnap home">
      <ArchMark />
      <span className={`font-display text-[1.7rem] leading-none font-semibold ${light ? "text-ivory" : "text-ink"}`}>
        WedSnap
      </span>
    </Link>
  );
}