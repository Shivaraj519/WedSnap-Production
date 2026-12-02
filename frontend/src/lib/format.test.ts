import { makePhoto } from "../test/fakes";
import { formatPhotoCount, formatPhotoMoment, formatWeddingDate, parseGalleryInput } from "./format";

describe("formatWeddingDate", () => {
  it("writes the date out in full", () => {
    expect(formatWeddingDate("2026-12-06")).toBe("Sunday, 6 December 2026");
  });

  it("returns null when there is no date", () => {
    expect(formatWeddingDate(null)).toBeNull();
    expect(formatWeddingDate("nonsense")).toBeNull();
  });
});

describe("formatPhotoCount", () => {
  it("handles one, many and none", () => {
    expect(formatPhotoCount(1)).toBe("1 photo");
    expect(formatPhotoCount(0)).toBe("0 photos");
    expect(formatPhotoCount(1280)).toBe("1,280 photos");
  });
});

describe("formatPhotoMoment", () => {
  it("shows the camera's own time without shifting it", () => {
    const text = formatPhotoMoment(makePhoto(1, { taken_at: "2026-12-06T10:30:00+00:00" }));
    expect(text).toContain("6 Dec");
    expect(text.toLowerCase()).toContain("10:30");
  });

  it("falls back to the upload time", () => {
    expect(formatPhotoMoment(makePhoto(1))).toContain("Dec");
  });
});

describe("parseGalleryInput", () => {
  it.each([
    ["royal-wedding-2026", "royal-wedding-2026"],
    ["  Royal Wedding 2026  ", "royal-wedding-2026"],
    ["https://wedsnap.app/wedding/asha-and-ravi", "asha-and-ravi"],
    ["http://localhost:5173/wedding/asha-and-ravi/?x=1#top", "asha-and-ravi"],
    ["Asha_and_Ravi", "asha-and-ravi"],
  ])("reads %s", (input, expected) => {
    expect(parseGalleryInput(input)).toBe(expected);
  });

  it.each(["", "   ", "ab", "!!!", "https://wedsnap.app/wedding/"])("rejects %j", (input) => {
    expect(parseGalleryInput(input)).toBeNull();
  });
});