import { Camera, Smartphone } from "lucide-react";

function Facts({ items }: { items: { term: string; detail: string }[] }) {
  return (
    <dl className="mt-6 divide-y divide-champagne/70 border-y border-champagne/70">
      {items.map((item) => (
        <div key={item.term} className="grid gap-1 py-3.5 sm:grid-cols-[8.5rem_1fr] sm:gap-5">
          <dt className="font-medium">{item.term}</dt>
          <dd className="text-stone-deep">{item.detail}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Cameras() {
  return (
    <section id="cameras" className="scroll-mt-4">
      <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-28">
        <h2 className="max-w-2xl text-[clamp(2.3rem,4.6vw,3.6rem)]">One upload system, two ways to connect a camera</h2>

        <div className="mt-14 grid gap-14 lg:grid-cols-2 lg:gap-0">
          <div className="lg:pr-14">
            <Smartphone size={34} strokeWidth={1.25} className="text-terracotta" aria-hidden="true" />
            <h3 className="mt-4 text-[2rem]">Android phone</h3>
            <p className="mt-3 text-stone-deep">
              The phone connects by USB cable. The bridge checks its camera folder every few seconds and sends anything new.
            </p>
            <Facts
              items={[
                { term: "You need", detail: "A Windows laptop, a USB cable, and USB debugging switched on and approved on the phone." },
                { term: "How fast", detail: "Photos arrive within moments of being taken, but not in the same instant." },
              ]}
            />
          </div>

          <div className="lg:border-l lg:border-champagne lg:pl-14">
            <Camera size={34} strokeWidth={1.25} className="text-terracotta" aria-hidden="true" />
            <h3 className="mt-4 text-[2rem]">DSLR and mirrorless cameras</h3>
            <p className="mt-3 text-stone-deep">
              WedSnap does not talk to a camera directly. It works with the tethering software your camera's maker provides,
              which saves each shot into a folder on the laptop. WedSnap watches that folder.
            </p>
            <Facts
              items={[
                { term: "You need", detail: "A camera that its maker's tethering software supports, set to save JPEG files." },
                { term: "RAW files", detail: "Not uploaded for now. Keep JPEG switched on, alone or alongside RAW." },
                { term: "More brands", detail: "Each maker's software is handled separately, so support can grow without changing anything else." },
              ]}
            />
          </div>
        </div>

        <p className="mt-12 max-w-2xl text-stone-deep">
          Both routes feed the same upload system, so the queue, retries and duplicate checks behave the same way for a phone and
          for a camera.
        </p>
      </div>
    </section>
  );
}