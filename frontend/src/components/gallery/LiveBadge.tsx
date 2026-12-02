import type { ConnectionState } from "../../hooks/useGallery";

const TEXT: Record<ConnectionState, string> = {
  connecting: "Connecting",
  live: "Live",
  polling: "Checking for new photos every few seconds",
};

export function LiveBadge({ connection }: { connection: ConnectionState }) {
  const live = connection === "live";
  return (
    <span className="inline-flex items-center gap-2 text-sm text-stone-deep" role="status">
      <span
        aria-hidden="true"
        className={`h-2 w-2 rounded-full ${live ? "animate-breathe bg-terracotta" : "bg-champagne"}`}
      />
      <span className={connection === "polling" ? "hidden sm:inline" : undefined}>{TEXT[connection]}</span>
      {connection === "polling" && <span className="sm:hidden">Updating</span>}
    </span>
  );
}