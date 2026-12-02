const HEIGHTS = [220, 160, 280, 190, 240, 170, 260, 200];

export function GallerySkeleton() {
  return (
    <div role="status" aria-label="Loading the gallery">
      <div className="flex min-h-[46svh] items-center justify-center bg-ivory">
        <div className="space-y-4 text-center" aria-hidden="true">
          <div className="mx-auto h-14 w-64 animate-breathe bg-sand" />
          <div className="mx-auto h-5 w-40 animate-breathe bg-sand" />
        </div>
      </div>
      <div className="mx-auto grid max-w-[1500px] grid-cols-2 gap-2 px-4 pb-10 sm:grid-cols-3 sm:gap-3 sm:px-6 lg:grid-cols-4" aria-hidden="true">
        {HEIGHTS.map((height, index) => (
          <div key={index} className="animate-breathe bg-sand" style={{ height, animationDelay: `${index * 120}ms` }} />
        ))}
      </div>
      <span className="sr-only">Loading the gallery</span>
    </div>
  );
}