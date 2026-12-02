import type { PublicPhoto } from "./api";

const SLUG_PATTERN = /^[a-z0-9]+(-[a-z0-9]+)*$/;

export function formatWeddingDate(isoDate: string | null): string | null {
  if (!isoDate) return null;
  const [year, month, day] = isoDate.split("-").map(Number);
  if (!year || !month || !day) return null;
  // Built from parts so the date never shifts with the visitor's time zone.
  return new Date(year, month - 1, day).toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function formatPhotoCount(count: number): string {
  return `${count.toLocaleString("en-IN")} ${count === 1 ? "photo" : "photos"}`;
}

/** When the photo was taken. Camera clocks have no time zone, so those times are shown as recorded. */
export function formatPhotoMoment(photo: PublicPhoto): string {
  const options: Intl.DateTimeFormatOptions = {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  };
  if (photo.taken_at) {
    return new Date(photo.taken_at).toLocaleString("en-GB", { ...options, timeZone: "UTC" });
  }
  return new Date(photo.created_at).toLocaleString("en-GB", options);
}

/**
 * Turns what a guest typed or pasted into a gallery address, or null if it cannot be one.
 * Accepts "royal-wedding-2026", "Royal Wedding 2026" and full links ending in /wedding/royal-wedding-2026.
 */
export function parseGalleryInput(input: string): string | null {
  let text = input.trim();
  if (!text) return null;
  const marker = text.toLowerCase().indexOf("/wedding/");
  if (marker !== -1) {
    text = text.slice(marker + "/wedding/".length).split(/[/?#]/)[0] ?? "";
  }
  const slug = text
    .toLowerCase()
    .replace(/[\s_]+/g, "-")
    .replace(/[^a-z0-9-]/g, "")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "");
  if (slug.length < 3 || slug.length > 80 || !SLUG_PATTERN.test(slug)) return null;
  return slug;
}