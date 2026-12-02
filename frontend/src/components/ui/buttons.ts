export type ButtonVariant = "primary" | "secondary" | "quiet";

const base =
  "inline-flex items-center justify-center gap-2 rounded-[3px] px-6 py-3 text-base font-medium transition-colors duration-200 disabled:cursor-not-allowed disabled:opacity-50";

const variants: Record<ButtonVariant, string> = {
  primary: "bg-terracotta-deep text-white hover:bg-[#7d3f12]",
  secondary: "border border-ink/70 text-ink hover:bg-ink hover:text-ivory",
  quiet: "px-2 text-terracotta-deep underline decoration-terracotta/40 underline-offset-4 hover:decoration-terracotta-deep",
};

/** Class names for anything that should look like a button: <button>, <a> or a router <Link>. */
export function buttonClass(variant: ButtonVariant = "primary", extra = ""): string {
  return `${base} ${variants[variant]} ${extra}`.trim();
}