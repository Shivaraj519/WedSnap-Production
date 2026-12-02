import { useState } from "react";
import type { PublicWedding } from "../../lib/api";
import { formatWeddingDate } from "../../lib/format";

function namesOf(wedding: PublicWedding) {
  return { one: wedding.partner_one, two: wedding.partner_two };
}

export function GalleryHero({ wedding, slug }: { wedding: PublicWedding; slug: string }) {
  const [coverFailed, setCoverFailed] = useState(false);
  // Keep this wedding's cover fixed and local; other weddings retain admin-managed covers.
  const isFixedTestWeddingCover = slug === "test-wedding";
  const coverImage = isFixedTestWeddingCover
    ? "/images/vinutha-mayuresh-cover.webp"
    : wedding.cover_image_url;
  const hasCover = Boolean(coverImage) && (isFixedTestWeddingCover || !coverFailed);
  const { one, two } = namesOf(wedding);
  const date = formatWeddingDate(wedding.wedding_date);
  const titleIsNames = wedding.title.replace(/\s+/g, " ").trim().toLowerCase() === `${one} & ${two}`.toLowerCase();

  return (
    <header className={`relative isolate overflow-hidden ${hasCover ? "bg-ink" : "bg-ivory"}`}>
      {hasCover && (
        <>
          <img
            src={coverImage ?? undefined}
            alt=""
            onError={() => setCoverFailed(true)}
            className="absolute inset-0 -z-20 h-full w-full object-cover object-[center_38%] sm:object-[center_40%]"
          />
          <div className="absolute inset-0 -z-10 bg-gradient-to-t from-ink/80 via-ink/30 to-ink/10" />
        </>
      )}

      <div
        className={`mx-auto flex max-w-5xl flex-col items-center justify-end px-6 text-center ${
          hasCover ? "min-h-[78svh] pt-24 pb-14 text-ivory" : "min-h-[58svh] justify-center py-20 text-ink"
        }`}
      >
        {!hasCover && (
          <svg viewBox="0 0 120 150" aria-hidden="true" className="mb-6 h-24 w-auto text-champagne">
            <path d="M8 146V62a52 52 0 0 1 104 0v84" fill="none" stroke="currentColor" strokeWidth="1.5" />
            <path d="M24 146V64a36 36 0 0 1 72 0v82" fill="none" stroke="currentColor" strokeWidth="1.5" />
          </svg>
        )}

        <h1 className="text-[clamp(3.4rem,11vw,8.5rem)] leading-[0.92] font-light">
          <span className="block">{one}</span>
          <span className={`my-1 block text-[0.42em] font-normal ${hasCover ? "text-champagne" : "text-terracotta"}`}>&amp;</span>
          <span className="block">{two}</span>
        </h1>

        {!titleIsNames && <p className="mt-6 font-display text-2xl">{wedding.title}</p>}
        {(date || wedding.venue) && (
          <div className={`mt-6 space-y-0.5 text-lg ${hasCover ? "text-ivory/90" : "text-stone-deep"}`}>
            {date && <p>{date}</p>}
            {wedding.venue && <p>{wedding.venue}</p>}
          </div>
        )}
      </div>
    </header>
  );
}