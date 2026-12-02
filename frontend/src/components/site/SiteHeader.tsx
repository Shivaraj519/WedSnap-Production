import { Menu, X } from "lucide-react";
import { useState } from "react";
import { buttonClass } from "../ui/buttons";
import { Logo } from "./Logo";

const LINKS = [
  { href: "#how-it-works", label: "How it works" },
  { href: "#cameras", label: "Cameras" },
  { href: "#guests", label: "For guests" },
  { href: "#photographers", label: "For photographers" },
  { href: "#privacy", label: "Privacy" },
];

export function SiteHeader() {
  const [open, setOpen] = useState(false);

  return (
    <header className="relative z-30">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-5 py-5 sm:px-8">
        <Logo />

        <nav aria-label="Main" className="hidden items-center gap-7 lg:flex">
          {LINKS.map((link) => (
            <a key={link.href} href={link.href} className="text-base text-ink/85 transition-colors hover:text-terracotta-deep">
              {link.label}
            </a>
          ))}
        </nav>

        <div className="hidden lg:block">
          <a href="#open-gallery" className={buttonClass("secondary", "py-2.5")}>
            Open a gallery
          </a>
        </div>

        <button
          type="button"
          className="-mr-2 p-2 lg:hidden"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X size={26} strokeWidth={1.5} /> : <Menu size={26} strokeWidth={1.5} />}
        </button>
      </div>

      {open && (
        <nav
          id="mobile-menu"
          aria-label="Main"
          className="absolute inset-x-0 top-full border-y border-champagne/60 bg-ivory px-5 pb-5 shadow-sm lg:hidden"
        >
          <ul className="divide-y divide-champagne/40">
            {LINKS.map((link) => (
              <li key={link.href}>
                <a href={link.href} onClick={() => setOpen(false)} className="block py-3.5 text-lg">
                  {link.label}
                </a>
              </li>
            ))}
            <li className="pt-4">
              <a href="#open-gallery" onClick={() => setOpen(false)} className={buttonClass("primary", "w-full")}>
                Open a gallery
              </a>
            </li>
          </ul>
        </nav>
      )}
    </header>
  );
}