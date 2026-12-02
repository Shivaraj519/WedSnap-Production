const STEPS = [
  {
    title: "The photographer shoots as usual.",
    body: "Nothing changes about how they work. They use their own phone or camera.",
  },
  {
    title: "A USB cable links it to a Windows laptop.",
    body: "The WedSnap bridge app on the laptop notices every new photo.",
  },
  {
    title: "Each photo is uploaded exactly as shot.",
    body: "The original file is stored untouched. If the internet drops, photos wait in a queue on the laptop and go up when it returns.",
  },
  {
    title: "Guests scan the QR code and watch the gallery fill.",
    body: "New photos appear on their screens by themselves, with no refreshing.",
  },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" className="scroll-mt-4 bg-sand">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-20 sm:px-8 lg:grid-cols-12 lg:py-28">
        <div className="lg:col-span-5">
          <h2 className="text-[clamp(2.3rem,4.6vw,3.6rem)]">From the camera to every guest's phone</h2>
          <p className="mt-5 max-w-md text-stone-deep">
            Four steps, and only the first one is the photographer's usual job.
          </p>
        </div>
        <ol className="lg:col-span-7">
          {STEPS.map((step, index) => (
            <li key={step.title} className="grid grid-cols-[3.5rem_1fr] gap-4 border-t border-champagne py-7 first:border-t-0 first:pt-0 sm:grid-cols-[4.5rem_1fr]">
              <span className="self-start font-display text-5xl leading-[0.85] text-terracotta [font-variant-numeric:lining-nums] sm:text-6xl" aria-hidden="true">
                {index + 1}
              </span>
              <div>
                <h3 className="text-[1.6rem] sm:text-[1.9rem]">{step.title}</h3>
                <p className="mt-2 max-w-lg text-stone-deep">{step.body}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}