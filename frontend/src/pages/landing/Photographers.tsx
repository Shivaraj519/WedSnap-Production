const ITEMS = [
  {
    title: "See everything at a glance",
    body: "A status page shows whether the phone or camera is connected, what is uploading right now, and anything that failed.",
  },
  {
    title: "Problems fix themselves",
    body: "A photo that cannot upload waits on the laptop and tries again by itself. A failed one can be re-sent with one click.",
  },
  {
    title: "Nothing is added twice",
    body: "If the same photo is sent again, WedSnap recognises it and keeps a single copy.",
  },
  {
    title: "Stay in control",
    body: "Hide or delete any photo, turn downloads off, or cut off a laptop's access straight from the dashboard.",
  },
];

export function Photographers() {
  return (
    <section id="photographers" className="scroll-mt-4">
      <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8 lg:py-28">
        <h2 className="max-w-2xl text-[clamp(2.3rem,4.6vw,3.6rem)]">Made for whoever is holding the camera</h2>
        <div className="mt-12 grid gap-x-16 border-t border-champagne sm:grid-cols-2">
          {ITEMS.map((item) => (
            <div key={item.title} className="border-b border-champagne py-8">
              <h3 className="text-[1.75rem]">{item.title}</h3>
              <p className="mt-2 max-w-md text-stone-deep">{item.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}