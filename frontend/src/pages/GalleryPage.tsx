import { CloudOff, Images } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { GalleryHero } from "../components/gallery/GalleryHero";
import { GallerySkeleton } from "../components/gallery/GallerySkeleton";
import { GalleryToolbar } from "../components/gallery/GalleryToolbar";
import { Lightbox } from "../components/gallery/Lightbox";
import { NewPhotosPill } from "../components/gallery/NewPhotosPill";
import { PhotoGrid } from "../components/gallery/PhotoGrid";
import { ArchMark } from "../components/site/Logo";
import { GalleryFinder } from "../components/site/GalleryFinder";
import { buttonClass } from "../components/ui/buttons";
import { StatePanel } from "../components/ui/StatePanel";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useGallery } from "../hooks/useGallery";

const NEAR_TOP_PX = 400;

export default function GalleryPage() {
  const { slug = "" } = useParams();
  const gallery = useGallery(slug);
  const { status, wedding, photos, total, hasMore, loadingMore, loadMoreFailed, unseenCount } = gallery;
  const { markSeen, loadMore, refreshLinks } = gallery;
  const [openId, setOpenId] = useState<string | null>(null);
  const [scrolledDown, setScrolledDown] = useState(false);
  const sentinel = useRef<HTMLDivElement>(null);
  const toolbarAnchor = useRef<HTMLDivElement>(null);

  const names = wedding ? `${wedding.partner_one} & ${wedding.partner_two}` : "";
  useDocumentTitle(wedding ? `${names}: wedding photos` : "WedSnap");

  // Remember whether the visitor is near the top, so "new photos" can offer a way back up.
  useEffect(() => {
    const onScroll = () => {
      const down = window.scrollY > NEAR_TOP_PX;
      setScrolledDown(down);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!scrolledDown && unseenCount > 0) markSeen();
  }, [scrolledDown, unseenCount, markSeen]);

  // Load older photos as the visitor nears the bottom.
  useEffect(() => {
    const node = sentinel.current;
    if (!node || !hasMore || loadMoreFailed) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) loadMore();
      },
      { rootMargin: "900px 0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasMore, loadMoreFailed, loadMore, photos.length, status]);

  const closeViewer = useCallback(() => setOpenId(null), []);

  const backToTop = () => {
    markSeen();
    const top = toolbarAnchor.current?.offsetTop ?? 0;
    window.scrollTo({ top, behavior: "smooth" });
  };

  if (status === "loading") return <GallerySkeleton />;

  if (status === "not-found") {
    return (
      <main className="mx-auto flex min-h-svh max-w-xl flex-col justify-center gap-6 px-6 py-16">
        <ArchMark className="h-10 w-10" />
        <h1 className="text-5xl">That gallery isn't available</h1>
        <p className="text-stone-deep">
          Check the link or code you were given. The gallery may also have been switched off by the couple or the photographer.
        </p>
        <GalleryFinder label="Try another link or code" />
        <Link to="/" className={buttonClass("quiet", "self-start")}>
          About WedSnap
        </Link>
      </main>
    );
  }

  if (status === "error" || !wedding) {
    return (
      <main className="flex min-h-svh items-center justify-center">
        <StatePanel icon={<CloudOff size={44} strokeWidth={1.25} />} title="The photos aren't loading" role="alert">
          <p>{gallery.errorMessage}</p>
          <button type="button" onClick={gallery.reload} className={buttonClass("primary")}>
            Try again
          </button>
        </StatePanel>
      </main>
    );
  }

  return (
    <div>
      <GalleryHero wedding={wedding} slug={slug} />
      <div ref={toolbarAnchor} />
      <GalleryToolbar names={names} total={total} connection={gallery.connection} />

      <main className="mx-auto max-w-[1500px] px-2 py-3 sm:px-6 sm:py-6">
        {photos.length === 0 ? (
          <StatePanel icon={<Images size={46} strokeWidth={1.1} />} title="Photos will appear here">
            <p>The photographer is getting started. This page updates by itself, so you can keep it open.</p>
          </StatePanel>
        ) : (
          <>
            <PhotoGrid photos={photos} freshIds={gallery.freshIds} onOpen={setOpenId} onImageError={refreshLinks} />

            <div ref={sentinel} className="flex min-h-24 items-center justify-center py-8">
              {loadMoreFailed ? (
                <div role="alert" className="space-y-3 text-center">
                  <p className="text-stone-deep">More photos couldn't be loaded.</p>
                  <button type="button" onClick={loadMore} className={buttonClass("secondary")}>
                    Try again
                  </button>
                </div>
              ) : hasMore ? (
                <p className="flex items-center gap-2 text-stone-deep" role="status">
                  {loadingMore ? "Loading more photos" : "Scroll for more photos"}
                </p>
              ) : (
                <p className="text-stone-deep">That's every photo so far.</p>
              )}
            </div>
          </>
        )}
      </main>

      {scrolledDown && unseenCount > 0 && <NewPhotosPill count={unseenCount} onClick={backToTop} />}

      {openId && (
        <Lightbox
          photos={photos}
          openId={openId}
          total={total}
          slug={slug}
          allowDownloads={wedding.allow_downloads}
          hasMore={hasMore}
          onLoadMore={loadMore}
          onNavigate={setOpenId}
          onClose={closeViewer}
          onImageError={refreshLinks}
        />
      )}
    </div>
  );
}