import { vi } from "vitest";
import type { PhotoPage, PublicPhoto, PublicWedding } from "../lib/api";

export function makePhoto(seq: number, overrides: Partial<PublicPhoto> = {}): PublicPhoto {
  return {
    id: `photo-${seq}`,
    seq,
    width: 800,
    height: 600,
    taken_at: null,
    created_at: "2026-12-06T10:00:00Z",
    original_filename: `IMG_${String(seq).padStart(4, "0")}.jpg`,
    thumb_url: `https://files.test/${seq}/thumb.jpg?token=t`,
    preview_url: `https://files.test/${seq}/preview.jpg?token=t`,
    ...overrides,
  };
}

export function makeWedding(overrides: Partial<PublicWedding> = {}): PublicWedding {
  return {
    slug: "asha-and-ravi",
    title: "Asha & Ravi",
    partner_one: "Asha",
    partner_two: "Ravi",
    wedding_date: "2026-12-06",
    venue: "Grand Palace, Bengaluru",
    allow_downloads: true,
    cover_image_url: null,
    ...overrides,
  };
}

/** A tiny in-memory copy of the backend's gallery endpoints, so tests behave like the real thing. */
export class FakeServer {
  photos: PublicPhoto[] = [];
  wedding: PublicWedding | null = makeWedding();
  failWith: number | "network" | null = null; // applies to every request while set
  requests: string[] = [];

  add(...seqs: number[]) {
    for (const seq of seqs) this.photos.push(makePhoto(seq));
  }

  remove(seq: number) {
    this.photos = this.photos.filter((photo) => photo.seq !== seq);
  }

  private page(url: URL): PhotoPage {
    const limit = Number(url.searchParams.get("limit") ?? 30);
    const before = url.searchParams.get("before");
    const after = url.searchParams.get("after");
    let visible = [...this.photos];
    if (after !== null) {
      visible = visible.filter((p) => p.seq > Number(after)).sort((a, b) => a.seq - b.seq);
    } else {
      if (before !== null) visible = visible.filter((p) => p.seq < Number(before));
      visible.sort((a, b) => b.seq - a.seq);
    }
    const items = visible.slice(0, limit);
    return {
      items,
      has_more: visible.length > limit,
      total: this.photos.length,
      latest_seq: this.photos.reduce((best, p) => Math.max(best, p.seq), 0),
    };
  }

  install() {
    const handler = async (input: RequestInfo | URL): Promise<Response> => {
      const url = new URL(String(input), "http://localhost");
      this.requests.push(url.pathname + url.search);
      if (this.failWith === "network") throw new TypeError("Failed to fetch");
      if (this.failWith) return json({ detail: "Server trouble" }, this.failWith);
      if (url.pathname.endsWith("/photos")) {
        return this.wedding ? json(this.page(url)) : json({ detail: "Wedding not found" }, 404);
      }
      return this.wedding ? json(this.wedding) : json({ detail: "Wedding not found" }, 404);
    };
    vi.stubGlobal("fetch", vi.fn(handler));
    return this;
  }
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

/** Stand-in for the browser's WebSocket that tests can drive by hand. */
export class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  static reset() {
    FakeWebSocket.instances = [];
  }
  static get last(): FakeWebSocket {
    const socket = FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
    if (!socket) throw new Error("No WebSocket has been opened");
    return socket;
  }

  url: string;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
  closed = false;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  close() {
    this.closed = true;
  }

  /** The server sends something to the browser. */
  receive(message: unknown) {
    this.onmessage?.({ data: JSON.stringify(message) } as MessageEvent);
  }

  /** The connection drops. */
  drop() {
    this.closed = true;
    this.onclose?.();
  }
}