import { ArrowUp } from "lucide-react";

export function NewPhotosPill({ count, onClick }: { count: number; onClick: () => void }) {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-6 z-30 flex justify-center px-4">
      <button
        type="button"
        onClick={onClick}
        className="pointer-events-auto inline-flex items-center gap-2 rounded-full bg-ink px-5 py-3 text-base font-medium text-ivory shadow-lg transition-colors hover:bg-terracotta-deep"
      >
        <ArrowUp size={18} strokeWidth={1.75} aria-hidden="true" />
        {count === 1 ? "1 new photo" : `${count} new photos`}
      </button>
    </div>
  );
}