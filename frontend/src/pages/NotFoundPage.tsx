import { Link } from "react-router-dom";
import { ArchMark } from "../components/site/Logo";
import { buttonClass } from "../components/ui/buttons";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export default function NotFoundPage() {
  useDocumentTitle("Page not found: WedSnap");
  return (
    <main className="mx-auto flex min-h-svh max-w-xl flex-col items-start justify-center gap-6 px-6">
      <ArchMark className="h-10 w-10" />
      <h1 className="text-5xl">That page doesn't exist</h1>
      <p className="text-stone-deep">The address may have a typo, or the page may have moved.</p>
      <Link to="/" className={buttonClass("primary")}>
        Go to the home page
      </Link>
    </main>
  );
}