import { useMemo, useRef } from "react";
import { useColumnCount } from "../../hooks/useColumnCount";
import type { PublicPhoto } from "../../lib/api";
import { assignColumns, buildColumns, type Assignments } from "../../lib/masonry";
import { PhotoTile } from "./PhotoTile";

export function PhotoGrid({
  photos,
  freshIds,
  onOpen,
  onImageError,
}: {
  photos: PublicPhoto[];
  freshIds: ReadonlySet<string>;
  onOpen: (photoId: string) => void;
  onImageError: () => void;
}) {
  const columnCount = useColumnCount();
  const assignments = useRef<Assignments>(new Map());

  const columns = useMemo(() => {
    const next = assignColumns(photos, columnCount, assignments.current);
    assignments.current = next;
    return buildColumns(photos, next, columnCount);
  }, [photos, columnCount]);

  return (
    <div className="flex items-start gap-2 sm:gap-3" data-testid="photo-grid">
      {columns.map((column, columnIndex) => (
        <div key={columnIndex} className="flex min-w-0 flex-1 flex-col gap-2 sm:gap-3">
          {column.map((photo) => (
            <PhotoTile
              key={photo.id}
              photo={photo}
              isFresh={freshIds.has(photo.id)}
              eager={photos.indexOf(photo) < 6}
              onOpen={() => onOpen(photo.id)}
              onImageError={onImageError}
            />
          ))}
        </div>
      ))}
    </div>
  );
}