const POINTS = [
  "Photos live in private storage. Guests only receive links that stop working after a short time.",
  "Originals are stored exactly as shot and downloaded at full quality.",
  "Where a photo was taken is never copied into the gallery's records. The original files stay untouched.",
  "Guests do not need an account, and WedSnap does not scan or identify faces.",
  "The photographer can hide or delete any photo, or turn downloads off.",
  "A lost or borrowed laptop can be cut off instantly from the dashboard.",
];

export function Privacy() {
  return (
    <section id="privacy" className="scroll-mt-4 bg-ink text-ivory">
      <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 sm:px-8 lg:grid-cols-12 lg:py-28">
        <div className="lg:col-span-5">
          <h2 className="text-[clamp(2.3rem,4.6vw,3.6rem)]">Private by default</h2>
          <p className="mt-5 max-w-md text-ivory/80">
            A wedding gallery is for the people who were there. Each choice below is about keeping it that way.
          </p>
        </div>
        <ul className="divide-y divide-ivory/20 border-y border-ivory/20 lg:col-span-7">
          {POINTS.map((point) => (
            <li key={point} className="py-4 text-lg text-ivory/90">
              {point}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}