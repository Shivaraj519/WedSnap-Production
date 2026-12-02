export interface Tileable {
  id: string;
  seq: number;
  width: number | null;
  height: number | null;
}

export type Assignments = Map<string, number>;

function heightRatio(photo: Tileable): number {
  if (!photo.width || !photo.height) return 0.75;
  return photo.height / photo.width;
}

function shortestColumn(heights: number[]): number {
  let best = 0;
  for (let i = 1; i < heights.length; i += 1) {
    if (heights[i]! < heights[best]!) best = i;
  }
  return best;
}

/**
 * Decides which column each photo lives in.
 *
 * A photo keeps its column for as long as the page stays the same width, so when a new photo
 * arrives only the column it joins moves. New photos go on top of the shortest column; older
 * photos loaded later go below the shortest column. Photos are expected newest first.
 */
export function assignColumns(photos: Tileable[], columnCount: number, previous: Assignments): Assignments {
  const next: Assignments = new Map();
  const heights: number[] = new Array<number>(columnCount).fill(0);

  for (const photo of photos) {
    const column = previous.get(photo.id);
    if (column !== undefined && column < columnCount) {
      next.set(photo.id, column);
      heights[column]! += heightRatio(photo);
    }
  }

  const fresh = photos.filter((photo) => !next.has(photo.id));
  if (fresh.length === 0) return next;

  const kept = photos.filter((photo) => next.has(photo.id));
  const newestKept = kept.length > 0 ? Math.max(...kept.map((photo) => photo.seq)) : Number.NEGATIVE_INFINITY;

  const newer = fresh.filter((photo) => photo.seq > newestKept);
  const older = fresh.filter((photo) => photo.seq <= newestKept);
  // First load: fill from the newest photo down. Later arrivals: oldest of the new ones first.
  const order = kept.length === 0 ? [...newer].sort((a, b) => b.seq - a.seq) : [...newer].sort((a, b) => a.seq - b.seq);
  order.push(...older.sort((a, b) => b.seq - a.seq));

  for (const photo of order) {
    const column = shortestColumn(heights);
    next.set(photo.id, column);
    heights[column]! += heightRatio(photo);
  }
  return next;
}

/** Splits the photos into columns, each one newest first. */
export function buildColumns<T extends Tileable>(photos: T[], assignments: Assignments, columnCount: number): T[][] {
  const columns: T[][] = Array.from({ length: columnCount }, () => []);
  for (const photo of photos) {
    const column = assignments.get(photo.id) ?? 0;
    columns[column]!.push(photo);
  }
  return columns;
}