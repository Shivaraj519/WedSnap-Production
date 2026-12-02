interface ArchSpec {
  x: number;
  width: number;
  top: number;
  stops: [string, string, string];
  sun: { cx: number; cy: number; r: number };
  delay: string;
}

const BASE = 500;

const ARCHES: ArchSpec[] = [
  { x: 10, width: 140, top: 200, stops: ["#ede2d2", "#d5b58c", "#c8753d"], sun: { cx: 80, cy: 330, r: 26 }, delay: "0.15s" },
  { x: 170, width: 150, top: 62, stops: ["#f8f4ed", "#d5b58c", "#c8753d"], sun: { cx: 245, cy: 250, r: 34 }, delay: "0.3s" },
  { x: 340, width: 130, top: 262, stops: ["#d5b58c", "#c8753d", "#9a501c"], sun: { cx: 405, cy: 360, r: 22 }, delay: "0.45s" },
];

function archPath(x: number, width: number, top: number): string {
  const radius = width / 2;
  return `M ${x} ${BASE} V ${top + radius} A ${radius} ${radius} 0 0 1 ${x + width} ${top + radius} V ${BASE} Z`;
}

/** Decorative illustration: three wedding arches in warm light. Not a photograph. */
export function ArchScene({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 480 540" className={className} aria-hidden="true" focusable="false">
      <defs>
        {ARCHES.map((arch, index) => (
          <g key={index}>
            <linearGradient id={`arch-sky-${index}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={arch.stops[0]} />
              <stop offset="0.55" stopColor={arch.stops[1]} />
              <stop offset="1" stopColor={arch.stops[2]} />
            </linearGradient>
            <clipPath id={`arch-clip-${index}`}>
              <path d={archPath(arch.x, arch.width, arch.top)} />
            </clipPath>
          </g>
        ))}
      </defs>

      {ARCHES.map((arch, index) => (
        <g key={index} className="animate-rise" style={{ animationDelay: arch.delay }}>
          {/* thin outer frame, like a mat around a print */}
          <path
            d={archPath(arch.x - 9, arch.width + 18, arch.top - 9)}
            fill="none"
            stroke="#d5b58c"
            strokeWidth="1.25"
          />
          <g clipPath={`url(#arch-clip-${index})`}>
            <rect x={arch.x} y={arch.top} width={arch.width} height={BASE - arch.top} fill={`url(#arch-sky-${index})`} />
            <circle cx={arch.sun.cx} cy={arch.sun.cy} r={arch.sun.r} fill="#f8f4ed" opacity="0.85" />
            <path
              d={`M ${arch.x} ${BASE - 70} C ${arch.x + arch.width * 0.3} ${BASE - 120}, ${arch.x + arch.width * 0.6} ${BASE - 40}, ${arch.x + arch.width} ${BASE - 95} V ${BASE} H ${arch.x} Z`}
              fill="#292621"
              opacity="0.16"
            />
            <path
              d={`M ${arch.x} ${BASE - 30} C ${arch.x + arch.width * 0.4} ${BASE - 70}, ${arch.x + arch.width * 0.7} ${BASE - 10}, ${arch.x + arch.width} ${BASE - 45} V ${BASE} H ${arch.x} Z`}
              fill="#292621"
              opacity="0.22"
            />
          </g>
        </g>
      ))}
      <line x1="0" y1={BASE + 14} x2="480" y2={BASE + 14} stroke="#d5b58c" strokeWidth="1.25" />
    </svg>
  );
}