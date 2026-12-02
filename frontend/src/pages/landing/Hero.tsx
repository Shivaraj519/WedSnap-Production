import { ArchScene } from "../../components/site/ArchScene";
import { GalleryFinder } from "../../components/site/GalleryFinder";

export function Hero() {
  return (
    <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pt-6 pb-20 sm:px-8 lg:grid-cols-12 lg:gap-8 lg:pt-12 lg:pb-28">
      <div className="lg:col-span-7">
        <h1 className="text-[clamp(2.9rem,7.2vw,5.6rem)] font-medium">
          Wedding photos reach your guests before the night is over.
        </h1>
        <p className="mt-7 max-w-xl text-xl text-stone-deep">
          The photographer plugs a phone or camera into a laptop. Every shot goes to a private gallery that guests open by
          scanning a QR code. There is no app to install and no account to make.
        </p>
        <div className="mt-10 border-t border-champagne pt-8">
          <GalleryFinder id="open-gallery" label="Got a gallery link or code from the couple?" />
        </div>
      </div>

      <div className="lg:col-span-5">
        <ArchScene className="mx-auto w-full max-w-md lg:max-w-none" />
      </div>
    </section>
  );
}