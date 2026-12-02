import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import App from "../App";
import LandingPage from "./LandingPage";

function Where() {
  return <p data-testid="where">{useLocation().pathname}</p>;
}

function renderLanding() {
  return render(
    <MemoryRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/wedding/:slug" element={<Where />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("landing page", () => {
  it("explains the product in the order a visitor needs it", () => {
    renderLanding();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/reach your guests before the night is over/i);
    for (const name of [
      "From the camera to every guest's phone",
      "One upload system, two ways to connect a camera",
      "What guests get",
      "Made for whoever is holding the camera",
      "Private by default",
    ]) {
      expect(screen.getByRole("heading", { level: 2, name })).toBeInTheDocument();
    }
  });

  it("describes both camera routes honestly", () => {
    renderLanding();
    const cameras = document.getElementById("cameras")!;
    expect(within(cameras).getByText("Android phone")).toBeInTheDocument();
    expect(within(cameras).getByText(/does not talk to a camera directly/i)).toBeInTheDocument();
    expect(within(cameras).getAllByText(/tethering software/i).length).toBeGreaterThan(0);
  });

  it("has a menu whose links point at real sections", () => {
    renderLanding();
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const link of within(nav).getAllByRole("link")) {
      const target = link.getAttribute("href")!.slice(1);
      expect(document.getElementById(target), `section #${target}`).not.toBeNull();
    }
    expect(document.getElementById("open-gallery")).not.toBeNull();
  });

  it("opens and closes the phone menu", async () => {
    renderLanding();
    const toggle = screen.getByRole("button", { name: "Open menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Close menu" })).toHaveAttribute("aria-expanded", "true");
    expect(document.getElementById("mobile-menu")).not.toBeNull();
    await userEvent.click(within(document.getElementById("mobile-menu")!).getByRole("link", { name: "Privacy" }));
    expect(document.getElementById("mobile-menu")).toBeNull();
  });
});

describe("opening a gallery from the home page", () => {
  it("goes to the gallery for a typed code", async () => {
    renderLanding();
    await userEvent.type(screen.getByLabelText(/gallery link or code/i), "Royal Wedding 2026{Enter}");
    expect(screen.getByTestId("where")).toHaveTextContent("/wedding/royal-wedding-2026");
  });

  it("understands a pasted link", async () => {
    renderLanding();
    await userEvent.type(screen.getByLabelText(/gallery link or code/i), "https://wedsnap.app/wedding/asha-and-ravi");
    await userEvent.click(screen.getByRole("button", { name: "Open gallery" }));
    expect(screen.getByTestId("where")).toHaveTextContent("/wedding/asha-and-ravi");
  });

  it("explains what to enter when the box is empty or nonsense", async () => {
    renderLanding();
    await userEvent.click(screen.getByRole("button", { name: "Open gallery" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/enter the link or code you were given/i);
    expect(screen.getByLabelText(/gallery link or code/i)).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByTestId("where")).not.toBeInTheDocument();

    await userEvent.type(screen.getByLabelText(/gallery link or code/i), "!!");
    await userEvent.click(screen.getByRole("button", { name: "Open gallery" }));
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });
});

describe("routes", () => {
  it.each([
    ["/", /reach your guests/i],
    ["/no/such/page", /that page doesn't exist/i],
  ])("%s", (path, text) => {
    render(
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(text);
  });

  it("the not-found page leads home", async () => {
    render(
      <MemoryRouter initialEntries={["/oops"]}>
        <App />
      </MemoryRouter>,
    );
    await userEvent.click(screen.getByRole("link", { name: "Go to the home page" }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/reach your guests/i);
  });
});