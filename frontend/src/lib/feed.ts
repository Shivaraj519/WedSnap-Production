import type { PublicPhoto } from "./api";

/** Adds photos to the list (newest first). A photo that is already there gets its fresh links. */
export function mergePhotos(current: PublicPhoto[], incoming: PublicPhoto[]): PublicPhoto[] {
  if (incoming.length === 0) return current;
  const byId = new Map(current.map((photo) => [photo.id, photo]));
  for (const photo of incoming) byId.set(photo.id, photo);
  return [...byId.values()].sort((a, b) => b.seq - a.seq);
}

export function removePhoto(current: PublicPhoto[], photoId: string): PublicPhoto[] {
  return current.some((photo) => photo.id === photoId) ? current.filter((photo) => photo.id !== photoId) : current;
}

/**
 * Compares the newest page from the server with what is on screen and drops photos that were
 * hidden or deleted in the meantime. Only the range the page covers is checked.
 */
export function reconcileTopPage(current: PublicPhoto[], page: PublicPhoto[], pageHasMore: boolean): PublicPhoto[] {
  if (page.length === 0) {
    // The server says there are no visible photos at all.
    return pageHasMore ? current : [];
  }
  const onServer = new Set(page.map((photo) => photo.id));
  const lowest = pageHasMore ? Math.min(...page.map((photo) => photo.seq)) : Number.NEGATIVE_INFINITY;
  const kept = current.filter((photo) => photo.seq < lowest || onServer.has(photo.id));
  return mergePhotos(kept, page);
}

export function highestSeq(photos: PublicPhoto[], floor = 0): number {
  return photos.reduce((best, photo) => Math.max(best, photo.seq), floor);
}

export function lowestSeq(photos: PublicPhoto[]): number | null {
  if (photos.length === 0) return null;
  return photos.reduce((best, photo) => Math.min(best, photo.seq), Number.POSITIVE_INFINITY);
}