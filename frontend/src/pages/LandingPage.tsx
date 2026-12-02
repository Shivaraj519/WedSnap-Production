import { SiteFooter } from "../components/site/SiteFooter";
import { SiteHeader } from "../components/site/SiteHeader";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { Cameras } from "./landing/Cameras";
import { Guests } from "./landing/Guests";
import { Hero } from "./landing/Hero";
import { HowItWorks } from "./landing/HowItWorks";
import { Photographers } from "./landing/Photographers";
import { Privacy } from "./landing/Privacy";

export default function LandingPage() {
  useDocumentTitle("WedSnap: wedding photos for your guests, as they happen");
  return (
    <div id="top">
      <SiteHeader />
      <main>
        <Hero />
        <HowItWorks />
        <Cameras />
        <Guests />
        <Photographers />
        <Privacy />
      </main>
      <SiteFooter />
    </div>
  );
}