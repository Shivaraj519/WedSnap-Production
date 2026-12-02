import type { ConnectionState } from "../../hooks/useGallery";
import { formatPhotoCount } from "../../lib/format";
import { LiveBadge } from "./LiveBadge";

export function GalleryToolbar({
  names,
  total,
  connection,
}: {
  names: string;
  total: number;
  connection: ConnectionState;
}) {
  return (
    <div className="sticky top-0 z-20 border-b border-champagne/60 bg-ivory/92 backdrop-blur">
      <div className="mx-auto flex max-w-[1500px] items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <p className="truncate font-display text-2xl leading-none">{names}</p>
        <div className="flex shrink-0 items-center gap-4 text-sm">
          <LiveBadge connection={connection} />
          <span className="text-stone-deep" data-testid="photo-count">
            {formatPhotoCount(total)}
          </span>
        </div>
      </div>
    </div>
  );
}