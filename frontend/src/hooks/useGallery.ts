import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getPhotos, getWedding, type PublicPhoto, type PublicWedding } from "../lib/api";
import { wsUrl } from "../lib/config";
import { highestSeq, lowestSeq, mergePhotos, reconcileTopPage, removePhoto } from "../lib/feed";

export type GalleryStatus = "loading" | "ready" | "not-found" | "error";
export type ConnectionState = "connecting" | "live" | "polling";

export const FIRST_PAGE_SIZE = 30;
const OLDER_PAGE_SIZE = 30;
const CATCH_UP_PAGE_SIZE = 100;
const POLL_INTERVAL_MS = 5_000; // while the live connection is down
const SAFETY_POLL_INTERVAL_MS = 60_000; // while it is up, in case a message was missed
const RECONCILE_EVERY_MS = 30_000; // how often polling mode also checks for removed photos
const RECONNECT_BASE_MS = 1_000;
const RECONNECT_MAX_MS = 30_000;
const FRESH_HIGHLIGHT_MS = 8_000;
const URL_REFRESH_INTERVAL_MS = 45 * 60_000; // photo links expire after an hour
const URL_REFRESH_MIN_GAP_MS = 30_000;

export interface Gallery {
  status: GalleryStatus;
  errorMessage: string | null;
  wedding: PublicWedding | null;
  photos: PublicPhoto[]; // newest first
  total: number;
  hasMore: boolean;
  loadingMore: boolean;
  loadMoreFailed: boolean;
  connection: ConnectionState;
  /** Photos that arrived live in the last few seconds, for a short highlight. */
  freshIds: ReadonlySet<string>;
  /** Photos that arrived live since the visitor last was at the top of the page. */
  unseenCount: number;
  markSeen: () => void;
  loadMore: () => void;
  reload: () => void;
  /** Call when an image fails to load; fetches fresh links if the old ones have expired. */
  refreshLinks: () => void;
}

export function useGallery(slug: string): Gallery {
  const [status, setStatus] = useState<GalleryStatus>("loading");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [wedding, setWedding] = useState<PublicWedding | null>(null);
  const [photos, setPhotos] = useState<PublicPhoto[]>([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreFailed, setLoadMoreFailed] = useState(false);
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const [freshIds, setFreshIds] = useState<ReadonlySet<string>>(new Set());
  const [unseenCount, setUnseenCount] = useState(0);
  const [reloadToken, setReloadToken] = useState(0);

  // Refs hold the latest values for callbacks that outlive a single render.
  const photosRef = useRef<PublicPhoto[]>([]);
  const cursorRef = useRef(0); // highest photo number seen; only ever goes up
  const catchingUp = useRef(false);
  const catchUpAgain = useRef(false);
  const loadingMoreRef = useRef(false);
  const lastLinkRefresh = useRef(0);
  const socketRef = useRef<WebSocket | null>(null);

  const commit = useCallback((next: PublicPhoto[]) => {
    photosRef.current = next;
    setPhotos(next);
  }, []);

  // ---- first load -------------------------------------------------------------------------
  useEffect(() => {
    const controller = new AbortController();
    setStatus("loading");
    setErrorMessage(null);
    setWedding(null);
    commit([]);
    setTotal(0);
    setHasMore(false);
    setLoadMoreFailed(false);
    setUnseenCount(0);
    cursorRef.current = 0;

    Promise.all([
      getWedding(slug, controller.signal),
      getPhotos(slug, { limit: FIRST_PAGE_SIZE }, controller.signal),
    ])
      .then(([weddingData, page]) => {
        setWedding(weddingData);
        commit(page.items);
        cursorRef.current = highestSeq(page.items, page.latest_seq);
        setTotal(page.total);
        setHasMore(page.has_more);
        setStatus("ready");
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 404) {
          setStatus("not-found");
          return;
        }
        setErrorMessage(error instanceof ApiError ? error.message : "Something went wrong. Please try again.");
        setStatus("error");
      });

    return () => controller.abort();
  }, [slug, reloadToken, commit]);

  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  // ---- bringing in new photos ---------------------------------------------------------------
  const markFresh = useCallback((ids: string[]) => {
    if (ids.length === 0) return;
    setFreshIds((current) => new Set([...current, ...ids]));
    window.setTimeout(() => {
      setFreshIds((current) => {
        const next = new Set(current);
        ids.forEach((id) => next.delete(id));
        return next;
      });
    }, FRESH_HIGHLIGHT_MS);
  }, []);

  const catchUp = useCallback(async () => {
    if (catchingUp.current) {
      catchUpAgain.current = true; // run once more when the current round finishes
      return;
    }
    catchingUp.current = true;
    try {
      do {
        catchUpAgain.current = false;
        let more = true;
        while (more) {
          const page = await getPhotos(slug, { after: cursorRef.current, limit: CATCH_UP_PAGE_SIZE });
          const known = new Set(photosRef.current.map((photo) => photo.id));
          const arrivals = page.items.filter((photo) => !known.has(photo.id));
          if (page.items.length > 0) {
            commit(mergePhotos(photosRef.current, page.items));
            cursorRef.current = highestSeq(page.items, cursorRef.current);
          }
          setTotal(page.total);
          if (arrivals.length > 0) {
            markFresh(arrivals.map((photo) => photo.id));
            setUnseenCount((count) => count + arrivals.length);
          }
          more = page.has_more && page.items.length > 0;
        }
      } while (catchUpAgain.current);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) setStatus("not-found");
      // Any other problem is temporary; the next poll or message tries again.
    } finally {
      catchingUp.current = false;
    }
  }, [slug, commit, markFresh]);

  const reconcile = useCallback(async () => {
    try {
      const page = await getPhotos(slug, { limit: FIRST_PAGE_SIZE });
      commit(reconcileTopPage(photosRef.current, page.items, page.has_more));
      setTotal(page.total);
    } catch {
      /* try again next time */
    }
  }, [slug, commit]);

  // ---- older photos (scrolling down) ----------------------------------------------------------
  const loadMore = useCallback(() => {
    if (loadingMoreRef.current) return;
    const oldest = lowestSeq(photosRef.current);
    if (oldest === null) return;
    loadingMoreRef.current = true;
    setLoadingMore(true);
    setLoadMoreFailed(false);
    getPhotos(slug, { before: oldest, limit: OLDER_PAGE_SIZE })
      .then((page) => {
        commit(mergePhotos(photosRef.current, page.items));
        setHasMore(page.has_more);
        setTotal(page.total);
      })
      .catch(() => setLoadMoreFailed(true))
      .finally(() => {
        loadingMoreRef.current = false;
        setLoadingMore(false);
      });
  }, [slug, commit]);

  // ---- expired image links ----------------------------------------------------------------------
  const refreshLinks = useCallback(() => {
    const now = Date.now();
    if (now - lastLinkRefresh.current < URL_REFRESH_MIN_GAP_MS) return;
    lastLinkRefresh.current = now;
    void (async () => {
      try {
        const oldest = lowestSeq(photosRef.current);
        let before: number | undefined;
        for (let pages = 0; pages < 10; pages += 1) {
          const page = await getPhotos(slug, { limit: CATCH_UP_PAGE_SIZE, before });
          commit(mergePhotos(photosRef.current, page.items));
          const last = page.items[page.items.length - 1];
          if (!page.has_more || !last || (oldest !== null && last.seq <= oldest)) break;
          before = last.seq;
        }
      } catch {
        /* the next failed image will try again */
      }
    })();
  }, [slug, commit]);

  useEffect(() => {
    if (status !== "ready") return;
    const timer = window.setInterval(() => {
      lastLinkRefresh.current = 0;
      refreshLinks();
    }, URL_REFRESH_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [status, refreshLinks]);

  // ---- live connection --------------------------------------------------------------------------
  useEffect(() => {
    if (status !== "ready") return;
    let stopped = false;
    let attempt = 0;
    let reconnectTimer: number | undefined;

    const connect = () => {
      if (stopped) return;
      let socket: WebSocket;
      try {
        socket = new WebSocket(wsUrl(`/api/ws/weddings/${encodeURIComponent(slug)}`));
      } catch {
        setConnection("polling");
        return;
      }
      socketRef.current = socket;

      socket.onmessage = (event: MessageEvent) => {
        let message: { type?: string; latest_seq?: number; photo_id?: string };
        try {
          message = JSON.parse(String(event.data)) as typeof message;
        } catch {
          return;
        }
        if (message.type === "hello") {
          attempt = 0;
          setConnection("live");
          if ((message.latest_seq ?? 0) > cursorRef.current) void catchUp();
        } else if (message.type === "photo.added") {
          void catchUp();
        } else if (message.type === "photo.removed" && message.photo_id) {
          const before = photosRef.current.length;
          commit(removePhoto(photosRef.current, message.photo_id));
          if (photosRef.current.length < before) setTotal((count) => Math.max(0, count - 1));
        }
      };

      socket.onclose = () => {
        if (stopped) return;
        socketRef.current = null;
        setConnection("polling");
        const delay = Math.min(RECONNECT_MAX_MS, RECONNECT_BASE_MS * 2 ** attempt);
        attempt += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      };
    };

    setConnection("connecting");
    connect();

    const wakeUp = () => {
      if (document.visibilityState === "hidden") return;
      void catchUp();
      if (!socketRef.current && !stopped) {
        window.clearTimeout(reconnectTimer);
        attempt = 0;
        connect();
      }
    };
    document.addEventListener("visibilitychange", wakeUp);
    window.addEventListener("online", wakeUp);

    return () => {
      stopped = true;
      window.clearTimeout(reconnectTimer);
      document.removeEventListener("visibilitychange", wakeUp);
      window.removeEventListener("online", wakeUp);
      const socket = socketRef.current;
      socketRef.current = null;
      if (socket) {
        socket.onclose = null;
        socket.onmessage = null;
        socket.close();
      }
    };
  }, [status, slug, catchUp, commit]);

  // ---- polling fallback --------------------------------------------------------------------------
  useEffect(() => {
    if (status !== "ready") return;
    const live = connection === "live";
    const interval = live ? SAFETY_POLL_INTERVAL_MS : POLL_INTERVAL_MS;
    let sinceReconcile = 0;
    const timer = window.setInterval(() => {
      void catchUp();
      if (!live) {
        sinceReconcile += interval;
        if (sinceReconcile >= RECONCILE_EVERY_MS) {
          sinceReconcile = 0;
          void reconcile();
        }
      }
    }, interval);
    return () => window.clearInterval(timer);
  }, [status, connection, catchUp, reconcile]);

  const markSeen = useCallback(() => setUnseenCount(0), []);

  return {
    status,
    errorMessage,
    wedding,
    photos,
    total,
    hasMore,
    loadingMore,
    loadMoreFailed,
    connection,
    freshIds,
    unseenCount,
    markSeen,
    loadMore,
    reload,
    refreshLinks,
  };
}