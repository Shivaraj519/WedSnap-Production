import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { FakeServer, FakeWebSocket, makeWedding } from "../test/fakes";
import GalleryPage from "./GalleryPage";

let server: FakeServer;

beforeEach(() => {
  server = new FakeServer().install();
  FakeWebSocket.reset();
  vi.stubGlobal("WebSocket", FakeWebSocket);
});

afterEach(() => {
  vi.unstubAllGlobals();
  Object.defineProperty(window, "scrollY", { value: 0, configurable: true, writable: true });
});

function renderGallery(path = "/wedding/asha-and-ravi") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/wedding/:slug" element={<GalleryPage />} />
        <Route path="/" element={<p>home</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

const tiles = () => screen.queryAllByRole("button", { name: /^Open photo from/ });
const goLive = (latest = 0) => act(() => FakeWebSocket.last.receive({ type: "hello", latest_seq: latest }));

async function ready() {
  renderGallery();
  await screen.findByRole("heading", { level: 1, name: /Asha/ });
}

describe("loading and the wedding details", () => {
  it("shows a loading state first, then the names, date and venue", async () => {
    renderGallery();
    expect(screen.getByRole("status", { name: /loading the gallery/i })).toBeInTheDocument();
    const heading = await screen.findByRole("heading", { level: 1 });
    expect(heading).toHaveTextContent("Asha");
    expect(heading).toHaveTextContent("Ravi");
    expect(screen.getByText("Sunday, 6 December 2026")).toBeInTheDocument();
    expect(screen.getByText("Grand Palace, Bengaluru")).toBeInTheDocument();
    expect(document.title).toBe("Asha & Ravi: wedding photos");
  });

  it("shows the title too when it is not just the couple's names", async () => {
    server.wedding = makeWedding({ title: "The Royal Wedding" });
    await ready();
    expect(screen.getByText("The Royal Wedding")).toBeInTheDocument();
  });

  it("uses the cover picture when there is one, and copes if it fails to load", async () => {
    server.wedding = makeWedding({ cover_image_url: "https://files.test/cover.jpg?token=t" });
    const { container } = renderGallery();
    await screen.findByRole("heading", { level: 1 });
    const cover = container.querySelector("header img");
    expect(cover).toHaveAttribute("src", "https://files.test/cover.jpg?token=t");
    fireEvent.error(cover!);
    expect(container.querySelector("header img")).toBeNull();
    expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
  });
});

describe("the photos", () => {
  it("shows one tile per photo and the count", async () => {
    server.add(1, 2, 3);
    await ready();
    expect(tiles()).toHaveLength(3);
    expect(screen.getByTestId("photo-count")).toHaveTextContent("3 photos");
    expect(screen.getByText("That's every photo so far.")).toBeInTheDocument();
  });

  it("explains an empty gallery", async () => {
    await ready();
    expect(screen.getByRole("heading", { name: "Photos will appear here" })).toBeInTheDocument();
    expect(screen.getByText(/updates by itself/i)).toBeInTheDocument();
    expect(tiles()).toHaveLength(0);
  });

  it("shows a friendly page for a gallery that is not there", async () => {
    server.wedding = null;
    renderGallery("/wedding/nothing-here");
    expect(await screen.findByRole("heading", { name: "That gallery isn't available" })).toBeInTheDocument();
    expect(screen.getByLabelText("Try another link or code")).toBeInTheDocument();
  });

  it("shows an error with a way to try again", async () => {
    server.failWith = "network";
    renderGallery();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The photos aren't loading");
    expect(alert).toHaveTextContent(/can't reach the server/i);

    server.failWith = null;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByRole("heading", { level: 1 });
  });

  it("loads older photos when the end of the page comes into view", async () => {
    let seen: IntersectionObserverCallback | null = null;
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(callback: IntersectionObserverCallback) {
          seen = callback;
        }
        observe() {}
        disconnect() {}
      },
    );
    server.add(...Array.from({ length: 45 }, (_, i) => i + 1));
    await ready();
    expect(tiles()).toHaveLength(30);
    expect(screen.getByText("Scroll for more photos")).toBeInTheDocument();

    act(() => seen!([{ isIntersecting: true } as IntersectionObserverEntry], {} as IntersectionObserver));
    await waitFor(() => expect(tiles()).toHaveLength(45));
  });

  it("offers a retry when older photos fail to load", async () => {
    let seen: IntersectionObserverCallback | null = null;
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(callback: IntersectionObserverCallback) {
          seen = callback;
        }
        observe() {}
        disconnect() {}
      },
    );
    server.add(...Array.from({ length: 45 }, (_, i) => i + 1));
    await ready();
    server.failWith = 502;
    act(() => seen!([{ isIntersecting: true } as IntersectionObserverEntry], {} as IntersectionObserver));
    const message = await screen.findByText("More photos couldn't be loaded.");
    expect(message).toBeInTheDocument();

    server.failWith = null;
    await userEvent.click(within(message.closest("[role=alert]") as HTMLElement).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(tiles()).toHaveLength(45));
  });

  it("asks for fresh links when a picture fails to load", async () => {
    server.add(1);
    await ready();
    const before = server.requests.length;
    const image = tiles()[0]!.querySelector("img")!;
    fireEvent.error(image);
    await waitFor(() => expect(server.requests.length).toBeGreaterThan(before));
  });
});

describe("live updates on the page", () => {
  it("shows the connection state", async () => {
    await ready();
    expect(screen.getByText("Connecting")).toBeInTheDocument();
    goLive();
    expect(screen.getByText("Live")).toBeInTheDocument();
    act(() => FakeWebSocket.last.drop());
    expect(screen.getByText(/every few seconds/i)).toBeInTheDocument();
  });

  it("adds a new photo without a refresh and updates the count", async () => {
    server.add(1, 2);
    await ready();
    goLive(2);
    server.add(3);
    act(() => FakeWebSocket.last.receive({ type: "photo.added", seq: 3, photo_id: "photo-3" }));
    await waitFor(() => expect(tiles()).toHaveLength(3));
    expect(screen.getByTestId("photo-count")).toHaveTextContent("3 photos");
  });

  it("removes a photo that the photographer took down", async () => {
    server.add(1, 2, 3);
    await ready();
    goLive(3);
    act(() => FakeWebSocket.last.receive({ type: "photo.removed", photo_id: "photo-2" }));
    expect(tiles()).toHaveLength(2);
    expect(screen.getByTestId("photo-count")).toHaveTextContent("2 photos");
  });

  it("offers a way back to the top when new photos arrive while scrolled down", async () => {
    server.add(1, 2);
    await ready();
    goLive(2);
    Object.defineProperty(window, "scrollY", { value: 1500, configurable: true, writable: true });
    fireEvent.scroll(window);

    server.add(3, 4);
    act(() => FakeWebSocket.last.receive({ type: "photo.added", seq: 4, photo_id: "photo-4" }));
    const pill = await screen.findByRole("button", { name: "2 new photos" });

    const scrollTo = vi.spyOn(window, "scrollTo");
    await userEvent.click(pill);
    expect(scrollTo).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /new photo/ })).not.toBeInTheDocument();
  });

  it("does not show that button to someone already at the top", async () => {
    server.add(1);
    await ready();
    goLive(1);
    server.add(2);
    act(() => FakeWebSocket.last.receive({ type: "photo.added", seq: 2, photo_id: "photo-2" }));
    await waitFor(() => expect(tiles()).toHaveLength(2));
    expect(screen.queryByRole("button", { name: /new photo/ })).not.toBeInTheDocument();
  });
});

describe("the full-screen viewer", () => {
  async function openFirst() {
    server.add(1, 2, 3);
    await ready();
    await userEvent.click(tiles()[0]!);
    return screen.getByRole("dialog", { name: "Photo viewer" });
  }

  it("opens on the chosen photo with a download link for the original", async () => {
    const dialog = await openFirst();
    expect(within(dialog).getByText("Photo 1 of 3")).toBeInTheDocument();
    const download = within(dialog).getByRole("link", { name: /download original/i });
    expect(download).toHaveAttribute("href", "/api/public/weddings/asha-and-ravi/photos/photo-3/download");
    expect(within(dialog).getByRole("img")).toHaveAttribute("src", "https://files.test/3/preview.jpg?token=t");
  });

  it("moves with the arrow buttons and the keyboard", async () => {
    const dialog = await openFirst();
    await userEvent.click(within(dialog).getByRole("button", { name: "Older photo" }));
    expect(within(dialog).getByText("Photo 2 of 3")).toBeInTheDocument();
    await userEvent.keyboard("{ArrowRight}");
    expect(within(dialog).getByText("Photo 3 of 3")).toBeInTheDocument();
    await userEvent.keyboard("{ArrowLeft}");
    expect(within(dialog).getByText("Photo 2 of 3")).toBeInTheDocument();
  });

  it("stops at the first and last photo", async () => {
    const dialog = await openFirst();
    expect(within(dialog).getByRole("button", { name: "Newer photo" })).toBeDisabled();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(within(dialog).getByRole("button", { name: "Older photo" })).toBeDisabled();
  });

  it("moves with a swipe", async () => {
    const dialog = await openFirst();
    fireEvent.touchStart(dialog, { touches: [{ clientX: 300 }] });
    fireEvent.touchEnd(dialog, { changedTouches: [{ clientX: 120 }] });
    expect(within(dialog).getByText("Photo 2 of 3")).toBeInTheDocument();
    fireEvent.touchStart(dialog, { touches: [{ clientX: 100 }] });
    fireEvent.touchEnd(dialog, { changedTouches: [{ clientX: 300 }] });
    expect(within(dialog).getByText("Photo 1 of 3")).toBeInTheDocument();
  });

  it("closes with Escape or the close button, and returns focus to the photo", async () => {
    const opener = tiles;
    const dialog = await openFirst();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener()[0]).toHaveFocus();

    await userEvent.click(tiles()[1]!);
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Close photo viewer" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(dialog).not.toBeInTheDocument();
  });

  it("keeps the page behind from scrolling while open", async () => {
    await openFirst();
    expect(document.body.style.overflow).toBe("hidden");
    await userEvent.keyboard("{Escape}");
    expect(document.body.style.overflow).toBe("");
  });

  it("keeps keyboard focus inside while open", async () => {
    const dialog = await openFirst();
    const close = within(dialog).getByRole("button", { name: "Close photo viewer" });
    expect(close).toHaveFocus();
    await userEvent.tab({ shift: true });
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
  });

  it("hides the download link when downloads are turned off", async () => {
    server.wedding = makeWedding({ allow_downloads: false });
    const dialog = await openFirst();
    expect(within(dialog).queryByRole("link", { name: /download/i })).not.toBeInTheDocument();
  });

  it("closes itself if the photo being viewed is removed", async () => {
    await openFirst();
    goLive(3);
    act(() => FakeWebSocket.last.receive({ type: "photo.removed", photo_id: "photo-3" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("explains when a photo cannot be shown", async () => {
    const dialog = await openFirst();
    fireEvent.error(within(dialog).getByRole("img"));
    expect(within(dialog).getByRole("alert")).toHaveTextContent(/couldn't be shown/i);
  });
});