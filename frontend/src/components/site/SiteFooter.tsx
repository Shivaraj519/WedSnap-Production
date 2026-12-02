import { Logo } from "./Logo";

export function SiteFooter() {
  return (
    <footer className="bg-sand">
      <div className="mx-auto flex max-w-6xl flex-col gap-8 px-5 py-14 sm:px-8 md:flex-row md:items-end md:justify-between">
        <div className="max-w-md">
          <Logo />
          <p className="mt-4 text-base text-stone-deep">
            Wedding photos from the photographer's camera to every guest's phone, while the day is still happening.
          </p>
        </div>
        <a href="#top" className="text-base text-terracotta-deep underline decoration-terracotta/40 underline-offset-4 hover:decoration-terracotta-deep">
          Back to the top
        </a>
      </div>
    </footer>
  );
}