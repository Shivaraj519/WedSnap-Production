import { apiUrl } from "./config";

export interface PublicWedding {
  slug: string;
  title: string;
  partner_one: string;
  partner_two: string;
  wedding_date: string | null; // YYYY-MM-DD
  venue: string | null;
  allow_downloads: boolean;
  cover_image_url: string | null;
}

export interface PublicPhoto {
  id: string;
  seq: number;
  width: number | null;
  height: number | null;
  taken_at: string | null;
  created_at: string;
  original_filename: string;
  thumb_url: string | null;
  preview_url: string | null;
}

export interface PhotoPage {
  items: PublicPhoto[];
  has_more: boolean;
  total: number;
  latest_seq: number;
}

export class ApiError extends Error {
  status: number; // 0 means the server could not be reached at all

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function friendlyMessage(status: number, detail: string | undefined): string {
  if (status === 404) return "We couldn't find that gallery.";
  if (status === 429) return "Too many requests right now. Please wait a moment and try again.";
  if (status >= 500) return detail ?? "The photos are temporarily unavailable. Please try again.";
  return detail ?? "Something went wrong. Please try again.";
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "We can't reach the server. Check your internet connection and try again.");
  }
  if (!response.ok) {
    let detail: string | undefined;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* the answer was not JSON; the friendly message is enough */
    }
    throw new ApiError(response.status, friendlyMessage(response.status, detail));
  }
  return (await response.json()) as T;
}

export function getWedding(slug: string, signal?: AbortSignal): Promise<PublicWedding> {
  return getJson<PublicWedding>(`/api/public/weddings/${encodeURIComponent(slug)}`, signal);
}

export interface PhotoQuery {
  limit?: number;
  before?: number;
  after?: number;
}

export function getPhotos(slug: string, query: PhotoQuery = {}, signal?: AbortSignal): Promise<PhotoPage> {
  const params = new URLSearchParams();
  if (query.limit !== undefined) params.set("limit", String(query.limit));
  if (query.before !== undefined) params.set("before", String(query.before));
  if (query.after !== undefined) params.set("after", String(query.after));
  const suffix = params.toString() ? `?${params}` : "";
  return getJson<PhotoPage>(`/api/public/weddings/${encodeURIComponent(slug)}/photos${suffix}`, signal);
}

/** Link that makes the browser save the full-quality original. */
export function downloadUrl(slug: string, photoId: string): string {
  return apiUrl(`/api/public/weddings/${encodeURIComponent(slug)}/photos/${photoId}/download`);
}