import { act, renderHook, waitFor } from "@testing-library/react";
import { FakeServer, FakeWebSocket, makePhoto } from "../test/fakes";
import { useGallery } from "./useGallery";

const SLUG = "asha-and-ravi";
let server: FakeServer;

beforeEach(() => {
  server = new FakeServer().install();
  FakeWebSocket.reset();
  vi.stubGlobal("WebSocket", FakeWebSocket);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function ready(slug = SLUG) {
  const hook = renderHook(() => useGallery(slug));
  await waitFor(() => expect(hook.result.current.status).toBe("ready"));
  return hook;
}

const seqs = (hook: { result: { current: { photos: { seq: number }[] } } }) => hook.result.current.photos.map((p) => p.seq);

describe("first load", () => {
  it("shows the wedding and the newest photos", async () => {
    server.add(1, 2, 3);
    const hook = await ready();
    expect(hook.result.current.wedding?.title).toBe("Asha & Ravi");
    expect(seqs(hook)).toEqual([3, 2, 1]);
    expect(hook.result.current.total).toBe(3);
    expect(hook.result.current.hasMore).toBe(false);
  });

  it("is ready with no photos for a gallery that is still empty", async () => {
    const hook = await ready();
    expect(hook.result.current.photos).toEqual([]);
    expect(hook.result.current.total).toBe(0);
  });

  it("reports a gallery that does not exist", async () => {
    server.wedding = null;
    const hook = renderHook(() => useGallery("nope-nope"));
    await waitFor(() => expect(hook.result.current.status).toBe("not-found"));
  });

  it("reports a server problem and recovers on reload", async () => {
    server.failWith = 502;
    const hook = renderHook(() => useGallery(SLUG));
    await waitFor(() => expect(hook.result.current.status).toBe("error"));
    expect(hook.result.current.errorMessage).toMatch(/Server trouble/);

    server.failWith = null;
    act(() => hook.result.current.reload());
    await waitFor(() => expect(hook.result.current.status).toBe("ready"));
  });

  it("reports an unreachable server", async () => {
    server.failWith = "network";
    const hook = renderHook(() => useGallery(SLUG));
    await waitFor(() => expect(hook.result.current.status).toBe("error"));
    expect(hook.result.current.errorMessage).toMatch(/can't reach the server/i);
  });

  it("flags more photos below when the first page is full", async () => {
    server.add(...Array.from({ length: 45 }, (_, i) => i + 1));
    const hook = await ready();
    expect(hook.result.current.photos).toHaveLength(30);
    expect(hook.result.current.hasMore).toBe(true);
    expect(hook.result.current.total).toBe(45);
  });
});

describe("older photos", () => {
  it("loads the next page when asked", async () => {
    server.add(...Array.from({ length: 45 }, (_, i) => i + 1));
    const hook = await ready();
    act(() => hook.result.current.loadMore());
    await waitFor(() => expect(hook.result.current.photos).toHaveLength(45));
    expect(hook.result.current.hasMore).toBe(false);
    expect(seqs(hook)[44]).toBe(1);
  });

  it("lets the visitor try again after a failure", async () => {
    server.add(...Array.from({ length: 45 }, (_, i) => i + 1));
    const hook = await ready();
    server.failWith = 502;
    act(() => hook.result.current.loadMore());
    await waitFor(() => expect(hook.result.current.loadMoreFailed).toBe(true));
    server.failWith = null;
    act(() => hook.result.current.loadMore());
    await waitFor(() => expect(hook.result.current.photos).toHaveLength(45));
    expect(hook.result.current.loadMoreFailed).toBe(false);
  });
});

describe("live updates", () => {
  it("opens the right socket and goes live on hello", async () => {
    const hook = await ready();
    expect(FakeWebSocket.last.url).toBe(`ws://${window.location.host}/api/ws/weddings/${SLUG}`);
    expect(hook.result.current.connection).toBe("connecting");
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 0 }));
    expect(hook.result.current.connection).toBe("live");
  });

  it("fetches a new photo when told about it", async () => {
    server.add(1, 2);
    const hook = await ready();
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 2 }));

    server.add(3);
    act(() => FakeWebSocket.last.receive({ type: "photo.added", seq: 3, photo_id: "photo-3" }));
    await waitFor(() => expect(seqs(hook)).toEqual([3, 2, 1]));
    expect(hook.result.current.total).toBe(3);
    expect(server.requests.at(-1)).toContain("after=2");
    expect(hook.result.current.freshIds.has("photo-3")).toBe(true);
    expect(hook.result.current.unseenCount).toBe(1);

    act(() => hook.result.current.markSeen());
    expect(hook.result.current.unseenCount).toBe(0);
  });

  it("catches up on photos taken between loading and connecting", async () => {
    server.add(1);
    const hook = await ready();
    server.add(2, 3);
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 3 }));
    await waitFor(() => expect(seqs(hook)).toEqual([3, 2, 1]));
  });

  it("does not ask the server again when nothing is new", async () => {
    server.add(1, 2);
    await ready();
    const before = server.requests.length;
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 2 }));
    expect(server.requests.length).toBe(before);
  });

  it("removes a photo that was hidden or deleted", async () => {
    server.add(1, 2, 3);
    const hook = await ready();
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 3 }));
    act(() => FakeWebSocket.last.receive({ type: "photo.removed", photo_id: "photo-2" }));
    expect(seqs(hook)).toEqual([3, 1]);
    expect(hook.result.current.total).toBe(2);
  });

  it("ignores messages it does not understand", async () => {
    server.add(1);
    const hook = await ready();
    act(() => {
      FakeWebSocket.last.onmessage?.({ data: "not json" } as MessageEvent);
      FakeWebSocket.last.receive({ type: "ping" });
    });
    expect(seqs(hook)).toEqual([1]);
  });

  it("pages through a large catch-up", async () => {
    const hook = await ready();
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 0 }));
    server.add(...Array.from({ length: 150 }, (_, i) => i + 1));
    act(() => FakeWebSocket.last.receive({ type: "photo.added", seq: 150, photo_id: "photo-150" }));
    await waitFor(() => expect(hook.result.current.photos).toHaveLength(150));
    expect(server.requests.filter((r) => r.includes("after="))).toHaveLength(2);
  });

  it("handles messages that arrive in a burst without duplicates", async () => {
    server.add(1);
    const hook = await ready();
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 1 }));
    server.add(2, 3, 4);
    act(() => {
      FakeWebSocket.last.receive({ type: "photo.added", seq: 2, photo_id: "photo-2" });
      FakeWebSocket.last.receive({ type: "photo.added", seq: 3, photo_id: "photo-3" });
      FakeWebSocket.last.receive({ type: "photo.added", seq: 4, photo_id: "photo-4" });
    });
    await waitFor(() => expect(seqs(hook)).toEqual([4, 3, 2, 1]));
  });

  it("closes the socket when the gallery is left", async () => {
    const hook = await ready();
    const socket = FakeWebSocket.last;
    hook.unmount();
    expect(socket.closed).toBe(true);
  });
});

describe("when the live connection is down", () => {
  async function readyWithFakeTimers() {
    vi.useFakeTimers();
    const hook = renderHook(() => useGallery(SLUG));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(hook.result.current.status).toBe("ready");
    return hook;
  }

  const advance = (ms: number) =>
    act(async () => {
      await vi.advanceTimersByTimeAsync(ms);
    });

  it("switches to polling and still shows new photos", async () => {
    server.add(1);
    const hook = await readyWithFakeTimers();
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 1 }));
    act(() => FakeWebSocket.last.drop());
    expect(hook.result.current.connection).toBe("polling");

    server.add(2);
    await advance(5_000);
    expect(seqs(hook)).toEqual([2, 1]);
  });

  it("reconnects with a growing delay and returns to live", async () => {
    await readyWithFakeTimers();
    expect(FakeWebSocket.instances).toHaveLength(1);
    act(() => FakeWebSocket.last.drop());
    await advance(999);
    expect(FakeWebSocket.instances).toHaveLength(1);
    await advance(1);
    expect(FakeWebSocket.instances).toHaveLength(2);

    act(() => FakeWebSocket.last.drop()); // second failure waits twice as long
    await advance(1_999);
    expect(FakeWebSocket.instances).toHaveLength(2);
    await advance(1);
    expect(FakeWebSocket.instances).toHaveLength(3);

    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 0 }));
  });

  it("goes back to live after reconnecting", async () => {
    const hook = await readyWithFakeTimers();
    act(() => FakeWebSocket.last.drop());
    expect(hook.result.current.connection).toBe("polling");
    await advance(1_000);
    act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: 0 }));
    expect(hook.result.current.connection).toBe("live");
  });

  it("notices removed photos while polling", async () => {
    server.add(1, 2, 3);
    const hook = await readyWithFakeTimers();
    act(() => FakeWebSocket.last.drop());
    server.remove(2);
    await advance(30_000);
    expect(seqs(hook)).toEqual([3, 1]);
    expect(hook.result.current.total).toBe(2);
  });

  it("keeps showing what it has when the server goes quiet", async () => {
    server.add(1, 2);
    const hook = await readyWithFakeTimers();
    act(() => FakeWebSocket.last.drop());
    server.failWith = "network";
    await advance(15_000);
    expect(seqs(hook)).toEqual([2, 1]);
    expect(hook.result.current.status).toBe("ready");

    server.failWith = null;
    server.add(3);
    await advance(5_000);
    expect(seqs(hook)).toEqual([3, 2, 1]);
  });

  it("shows the gallery as gone if it is taken down while open", async () => {
    server.add(1);
    const hook = await readyWithFakeTimers();
    act(() => FakeWebSocket.last.drop());
    server.wedding = null;
    await advance(5_000);
    expect(hook.result.current.status).toBe("not-found");
  });
});

describe("expired image links", () => {
  it("fetches fresh links, but not more than once every half minute", async () => {
    server.add(1, 2);
    const hook = await ready();
    const before = server.requests.length;

    server.photos = server.photos.map((p) => ({ ...p, thumb_url: `https://files.test/${p.seq}/thumb.jpg?token=new` }));
    act(() => hook.result.current.refreshLinks());
    await waitFor(() => expect(hook.result.current.photos[0]?.thumb_url).toContain("token=new"));
    const after = server.requests.length;
    expect(after).toBeGreaterThan(before);

    act(() => hook.result.current.refreshLinks());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(server.requests.length).toBe(after);
  });
});

describe("a different gallery", () => {
  it("starts fresh when the address changes", async () => {
    server.add(1, 2);
    const hook = renderHook(({ slug }) => useGallery(slug), { initialProps: { slug: SLUG } });
    await waitFor(() => expect(hook.result.current.status).toBe("ready"));
    server.photos = [makePhoto(9)];
    hook.rerender({ slug: "other-wedding" });
    await waitFor(() => expect(hook.result.current.status).toBe("ready"));
    expect(seqs(hook)).toEqual([9]);
    expect(FakeWebSocket.instances.length).toBeGreaterThanOrEqual(2);
  });
});