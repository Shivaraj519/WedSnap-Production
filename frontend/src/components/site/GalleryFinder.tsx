import { useId, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { parseGalleryInput } from "../../lib/format";
import { buttonClass } from "../ui/buttons";

/** Lets a guest type or paste the gallery link or code they were given. */
export function GalleryFinder({ id, label = "Gallery link or code" }: { id?: string; label?: string }) {
  const navigate = useNavigate();
  const inputId = useId();
  const errorId = useId();
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const slug = parseGalleryInput(value);
    if (!slug) {
      setError("Enter the link or code you were given, for example royal-wedding-2026.");
      return;
    }
    setError(null);
    navigate(`/wedding/${slug}`);
  }

  return (
    <form id={id} onSubmit={onSubmit} noValidate className="w-full max-w-xl">
      <label htmlFor={inputId} className="mb-2 block text-base font-medium text-ink">
        {label}
      </label>
      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          id={inputId}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="royal-wedding-2026"
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className="min-w-0 flex-1 rounded-[3px] border border-ink/40 bg-white px-4 py-3 text-base text-ink placeholder:text-stone focus:border-terracotta-deep"
        />
        <button type="submit" className={buttonClass("primary")}>
          Open gallery
        </button>
      </div>
      {error && (
        <p id={errorId} role="alert" className="mt-2 text-base text-terracotta-deep">
          {error}
        </p>
      )}
    </form>
  );
}