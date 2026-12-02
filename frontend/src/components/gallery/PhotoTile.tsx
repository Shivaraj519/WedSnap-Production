import { useEffect, useState } from "react";
import type { PublicPhoto } from "../../lib/api";
import { formatPhotoMoment } from "../../lib/format";

export function PhotoTile({
  photo,
  isFresh,
  eager,
  onOpen,
  onImageError,
}: {
  photo: PublicPhoto;
  isFresh: boolean;
  eager: boolean;
  onOpen: () => void;
  onImageError: () => void;
}) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const ratio = photo.width && photo.height ? photo.width / photo.height : 4 / 3;

  // A refreshed link means the image deserves another try.
  useEffect(() => {
    setFailed(false);
    setLoaded(false);
  }, [photo.thumb_url]);

  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`Open photo from ${formatPhotoMoment(photo)}`}
      className={`group relative block w-full overflow-hidden bg-sand ${isFresh ? "animate-arrive" : ""}`}
      style={{ aspectRatio: String(ratio) }}
    >
      {photo.thumb_url && !failed && (
        <img
          src={photo.thumb_url}
          alt=""
          loading={eager ? "eager" : "lazy"}
          decoding="async"
          onLoad={() => setLoaded(true)}
          onError={() => {
            setFailed(true);
            onImageError();
          }}
          className={`h-full w-full object-cover transition-opacity duration-500 ${loaded ? "opacity-100" : "opacity-0"}`}
        />
      )}
      <span className="absolute inset-0 bg-ink/0 transition-colors duration-200 group-hover:bg-ink/10" aria-hidden="true" />
    </button>
  );
}