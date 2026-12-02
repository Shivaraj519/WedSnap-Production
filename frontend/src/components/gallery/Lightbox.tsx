import { ChevronLeft, ChevronRight, Download, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { PublicPhoto } from "../../lib/api";
import { downloadUrl } from "../../lib/api";
import { formatPhotoMoment } from "../../lib/format";
import { buttonClass } from "../ui/buttons";

const SWIPE_DISTANCE = 50;

interface LightboxProps {
  photos: PublicPhoto[]; // newest first
  openId: string;
  total: number;
  slug: string;
  allowDownloads: boolean;
  hasMore: boolean;
  onLoadMore: () => void;
  onNavigate: (photoId: string) => void;
  onClose: () => void;
  onImageError: () => void;
}

export function Lightbox({
  photos,
  openId,
  total,
  slug,
  allowDownloads,
  hasMore,
  onLoadMore,
  onNavigate,
  onClose,
  onImageError,
}: LightboxProps) {
  const index = photos.findIndex((photo) => photo.id === openId);
  const photo = photos[index];
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const touchStartX = useRef<number | null>(null);
  const [loadedId, setLoadedId] = useState<string | null>(null);
  const [failedId, setFailedId] = useState<string | null>(null);

  // The photo can disappear while it is open (the photographer removed it).
  useEffect(() => {
    if (index === -1) onClose();
  }, [index, onClose]);

  const goTo = useCallback(
    (target: number) => {
      const next = photos[target];
      if (next) onNavigate(next.id);
    },
    [photos, onNavigate],
  );

  // Fetch more photos before the visitor reaches the end.
  useEffect(() => {
    if (hasMore && index >= photos.length - 3) onLoadMore();
  }, [hasMore, index, photos.length, onLoadMore]);

  // Keep the page behind still, and put focus back where it was when closing.
  useEffect(() => {
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();
    return () => {
      document.body.style.overflow = previousOverflow;
      previouslyFocused?.focus?.();
    };
  }, []);

  // Load the neighbours in advance so arrows feel instant.
  useEffect(() => {
    for (const neighbour of [photos[index - 1], photos[index + 1]]) {
      if (neighbour?.preview_url) new Image().src = neighbour.preview_url;
    }
  }, [photos, index]);

  // Keys are handled on the whole document, not on the dialog, because the browser drops
  // keyboard focus when the button that had it becomes disabled (at the first or last photo).
  const handleKey = useRef<(event: KeyboardEvent) => void>(() => {});
  handleKey.current = (event) => {
    if (event.key === "Escape") {
      onClose();
    } else if (event.key === "ArrowRight") {
      goTo(index + 1);
    } else if (event.key === "ArrowLeft") {
      goTo(index - 1);
    } else if (event.key === "Tab") {
      const focusable = dialogRef.current?.querySelectorAll<HTMLElement>("a[href], button:not([disabled])");
      if (!focusable || focusable.length === 0) return;
      const first = focusable[0]!;
      const last = focusable[focusable.length - 1]!;
      const active = document.activeElement as HTMLElement | null;
      const inside = active ? dialogRef.current?.contains(active) : false;
      if (!inside) {
        event.preventDefault();
        first.focus();
      } else if (event.shiftKey && active === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && active === last) {
        event.preventDefault();
        first.focus();
      }
    }
  };
  useEffect(() => {
    const listener = (event: KeyboardEvent) => handleKey.current(event);
    document.addEventListener("keydown", listener);
    return () => document.removeEventListener("keydown", listener);
  }, []);

  if (!photo) return null;

  const failed = failedId === photo.id;
  const loaded = loadedId === photo.id;
  const isFirst = index === 0;
  const isLast = index === photos.length - 1;

  return (
    <div
      ref={dialogRef}
      role="dialog"
      aria-modal="true"
      aria-label="Photo viewer"
      onTouchStart={(event) => {
        touchStartX.current = event.touches[0]?.clientX ?? null;
      }}
      onTouchEnd={(event) => {
        const start = touchStartX.current;
        const end = event.changedTouches[0]?.clientX;
        touchStartX.current = null;
        if (start === null || end === undefined) return;
        if (end - start < -SWIPE_DISTANCE) goTo(index + 1);
        else if (end - start > SWIPE_DISTANCE) goTo(index - 1);
      }}
      className="fixed inset-0 z-50 flex flex-col bg-ink text-ivory"
    >
      <div className="flex items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <p className="text-base text-ivory/80" aria-live="polite">
          Photo {index + 1} of {Math.max(total, photos.length)}
        </p>
        <button
          ref={closeRef}
          type="button"
          onClick={onClose}
          aria-label="Close photo viewer"
          className="rounded-[3px] p-2 text-ivory hover:bg-ivory/10"
        >
          <X size={26} strokeWidth={1.5} aria-hidden="true" />
        </button>
      </div>

      <div className="relative flex min-h-0 flex-1 items-center justify-center px-2 sm:px-16">
        <button
          type="button"
          onClick={() => goTo(index - 1)}
          disabled={isFirst}
          aria-label="Newer photo"
          className="absolute left-1 z-10 rounded-full bg-ink/60 p-2.5 text-ivory hover:bg-ink disabled:opacity-0 sm:left-4"
        >
          <ChevronLeft size={28} strokeWidth={1.5} aria-hidden="true" />
        </button>

        {failed ? (
          <p role="alert" className="max-w-sm text-center text-ivory/85">
            This photo couldn't be shown. We're fetching a fresh link, so try again in a moment.
          </p>
        ) : (
          <img
            key={photo.id}
            src={photo.preview_url ?? photo.thumb_url ?? undefined}
            alt={`Wedding photo from ${formatPhotoMoment(photo)}`}
            onLoad={() => setLoadedId(photo.id)}
            onError={() => {
              setFailedId(photo.id);
              onImageError();
            }}
            className={`max-h-full max-w-full object-contain transition-opacity duration-300 ${loaded ? "opacity-100" : "opacity-0"}`}
          />
        )}

        <button
          type="button"
          onClick={() => goTo(index + 1)}
          disabled={isLast}
          aria-label="Older photo"
          className="absolute right-1 z-10 rounded-full bg-ink/60 p-2.5 text-ivory hover:bg-ink disabled:opacity-0 sm:right-4"
        >
          <ChevronRight size={28} strokeWidth={1.5} aria-hidden="true" />
        </button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
        <p className="text-base text-ivory/80">{formatPhotoMoment(photo)}</p>
        {allowDownloads && (
          <a href={downloadUrl(slug, photo.id)} className={buttonClass("primary", "py-2.5")}>
            <Download size={18} strokeWidth={1.75} aria-hidden="true" />
            Download original
          </a>
        )}
      </div>
    </div>
  );
}