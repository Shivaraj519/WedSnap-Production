import { makePhoto } from "../test/fakes";
import { highestSeq, lowestSeq, mergePhotos, reconcileTopPage, removePhoto } from "./feed";

const seqs = (photos: { seq: number }[]) => photos.map((p) => p.seq);

describe("mergePhotos", () => {
  it("keeps the list newest first without duplicates", () => {
    const merged = mergePhotos([makePhoto(3), makePhoto(1)], [makePhoto(2), makePhoto(3)]);
    expect(seqs(merged)).toEqual([3, 2, 1]);
  });

  it("takes fresh links for a photo that is already listed", () => {
    const merged = mergePhotos([makePhoto(1)], [makePhoto(1, { thumb_url: "https://files.test/new" })]);
    expect(merged[0]?.thumb_url).toBe("https://files.test/new");
  });

  it("returns the same list when nothing arrives", () => {
    const current = [makePhoto(1)];
    expect(mergePhotos(current, [])).toBe(current);
  });
});

describe("removePhoto", () => {
  it("drops one photo", () => {
    expect(seqs(removePhoto([makePhoto(2), makePhoto(1)], "photo-2"))).toEqual([1]);
  });

  it("returns the same list for an unknown photo", () => {
    const current = [makePhoto(1)];
    expect(removePhoto(current, "nope")).toBe(current);
  });
});

describe("reconcileTopPage", () => {
  it("drops photos the server no longer shows, inside the page range", () => {
    const current = [makePhoto(5), makePhoto(4), makePhoto(3), makePhoto(2)];
    const page = [makePhoto(5), makePhoto(3), makePhoto(2)];
    expect(seqs(reconcileTopPage(current, page, false))).toEqual([5, 3, 2]);
  });

  it("leaves older photos alone when the page is only part of the gallery", () => {
    const current = [makePhoto(10), makePhoto(9), makePhoto(1)];
    const page = [makePhoto(10), makePhoto(9)];
    expect(seqs(reconcileTopPage(current, page, true))).toEqual([10, 9, 1]);
  });

  it("empties the list when the server has no visible photos", () => {
    expect(reconcileTopPage([makePhoto(1)], [], false)).toEqual([]);
  });
});

describe("cursor helpers", () => {
  it("finds the highest and lowest photo numbers", () => {
    const photos = [makePhoto(7), makePhoto(3), makePhoto(5)];
    expect(highestSeq(photos)).toBe(7);
    expect(highestSeq([], 12)).toBe(12);
    expect(lowestSeq(photos)).toBe(3);
    expect(lowestSeq([])).toBeNull();
  });
});