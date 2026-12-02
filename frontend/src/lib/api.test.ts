import { ApiError, downloadUrl, getPhotos, getWedding } from "./api";
import { FakeServer } from "../test/fakes";

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("loads a wedding", async () => {
    new FakeServer().install();
    const wedding = await getWedding("asha-and-ravi");
    expect(wedding.title).toBe("Asha & Ravi");
  });

  it("asks for photos with the right cursor", async () => {
    const server = new FakeServer().install();
    server.add(1, 2, 3);
    await getPhotos("asha-and-ravi", { limit: 2, before: 3 });
    await getPhotos("asha-and-ravi", { after: 1 });
    expect(server.requests).toEqual([
      "/api/public/weddings/asha-and-ravi/photos?limit=2&before=3",
      "/api/public/weddings/asha-and-ravi/photos?after=1",
    ]);
  });

  it("turns a 404 into a friendly error", async () => {
    const server = new FakeServer().install();
    server.wedding = null;
    await expect(getWedding("nope")).rejects.toMatchObject({ status: 404, message: "We couldn't find that gallery." });
  });

  it("reports a busy server", async () => {
    const server = new FakeServer().install();
    server.failWith = 429;
    await expect(getWedding("asha-and-ravi")).rejects.toMatchObject({ status: 429 });
  });

  it("reports an unreachable server with status 0", async () => {
    const server = new FakeServer().install();
    server.failWith = "network";
    const error = await getWedding("asha-and-ravi").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).message).toMatch(/can't reach the server/i);
  });

  it("builds the download link", () => {
    expect(downloadUrl("asha-and-ravi", "abc")).toBe("/api/public/weddings/asha-and-ravi/photos/abc/download");
  });
});