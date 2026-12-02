import { Download, Images, QrCode, Smartphone, Sparkles } from "lucide-react";

const POINTS = [
  { icon: QrCode, title: "Open it from a QR code", body: "No app to install and no sign-up." },
  { icon: Sparkles, title: "New photos appear by themselves", body: "The page stays up to date while it is open." },
  { icon: Images, title: "Browse and look closely", body: "A grid of every photo, and a full-screen view with swipe or arrow keys." },
  { icon: Download, title: "Keep the original", body: "Download any photo at the quality it was shot, unless the couple turns downloads off." },
  { icon: Smartphone, title: "Works on any screen", body: "Phones, tablets and laptops all get a layout made for them." },
];

const TILES = [
  { h: 150, from: "#ede2d2", to: "#d5b58c" },
  { h: 110, from: "#d5b58c", to: "#c8753d" },
  { h: 130, from: "#f8f4ed", to: "#d5b58c" },
  { h: 180, from: "#c8753d", to: "#9a501c" },
  { h: 120, from: "#ede2d2", to: "#c8753d" },
  { h: 140, from: "#d5b58c", to: "#ede2d2" },
];

/** A drawing of the guest gallery on a phone. Decorative; the tiles are not real photos. */
function PhoneIllustration() {
  const left = TILES.filter((_, index) => index % 2 === 0);
  const right = TILES.filter((_, index) => index % 2 === 1);
  const column = (tiles: typeof TILES) => (
    <div className="flex flex-1 flex-col gap-2">
      {tiles.map((tile, index) => (
        <div
          key={index}
          className="rounded-[2px]"
          style={{ height: tile.h, background: `linear-gradient(170deg, ${tile.from}, ${tile.to})` }}
        />
      ))}
    </div>
  );
  return (
    <div aria-hidden="true" className="mx-auto w-[15.5rem] rounded-[2.4rem] border border-ink/80 bg-ivory p-3 shadow-[0_30px_60px_-30px_rgba(41,38,33,0.45)] sm:w-[17rem]">
      <div className="mx-auto mb-3 h-1.5 w-16 rounded-full bg-ink/15" />
      <div className="mb-3 px-1">
        <div className="font-display text-2xl leading-none">Asha &amp; Ravi</div>
        <div className="mt-1.5 flex items-center gap-1.5 text-xs text-stone-deep">
          <span className="h-1.5 w-1.5 rounded-full bg-terracotta" />
          Live
        </div>
      </div>
      <div className="flex gap-2 overflow-hidden rounded-[1.4rem]">
        {column(left)}
        {column(right)}
      </div>
    </div>
  );
}

export function Guests() {
  return (
    <section id="guests" className="scroll-mt-4 bg-sand">
      <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 py-20 sm:px-8 lg:grid-cols-12 lg:py-28">
        <div className="lg:col-span-5">
          <PhoneIllustration />
        </div>
        <div className="lg:col-span-7 lg:pl-6">
          <h2 className="text-[clamp(2.3rem,4.6vw,3.6rem)]">What guests get</h2>
          <ul className="mt-8 divide-y divide-champagne">
            {POINTS.map(({ icon: Icon, title, body }) => (
              <li key={title} className="flex gap-4 py-4 first:pt-0">
                <Icon size={24} strokeWidth={1.4} className="mt-1 shrink-0 text-terracotta-deep" aria-hidden="true" />
                <div>
                  <h3 className="font-sans text-lg font-semibold tracking-normal">{title}</h3>
                  <p className="text-stone-deep">{body}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}