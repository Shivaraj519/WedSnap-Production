afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("config", () => {
  it("uses the page's own address for sockets in development", async () => {
    vi.stubEnv("VITE_API_URL", "");
    const { wsUrl, apiUrl } = await import("./config");
    expect(apiUrl("/api/x")).toBe("/api/x");
    expect(wsUrl("/api/ws/a")).toBe(`ws://${window.location.host}/api/ws/a`);
  });

  it("uses the deployed backend when VITE_API_URL is set", async () => {
    vi.stubEnv("VITE_API_URL", "https://api.example.com/");
    const { wsUrl, apiUrl } = await import("./config");
    expect(apiUrl("/api/x")).toBe("https://api.example.com/api/x");
    expect(wsUrl("/api/ws/a")).toBe("wss://api.example.com/api/ws/a");
  });
});