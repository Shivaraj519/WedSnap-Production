import { assignColumns, buildColumns, type Tileable } from "./masonry";

const photo = (seq: number, width = 800, height = 600): Tileable => ({ id: `p${seq}`, seq, width, height });
const newestFirst = (...seqs: number[]) => seqs.sort((a, b) => b - a).map((seq) => photo(seq));

describe("assignColumns", () => {
  it("spreads the first photos across the columns", () => {
    const photos = newestFirst(1, 2, 3, 4, 5, 6);
    const assigned = assignColumns(photos, 3, new Map());
    const columns = buildColumns(photos, assigned, 3);
    expect(columns.map((column) => column.length)).toEqual([2, 2, 2]);
  });

  it("keeps every column newest first", () => {
    const photos = newestFirst(1, 2, 3, 4, 5, 6, 7, 8);
    const columns = buildColumns(photos, assignColumns(photos, 3, new Map()), 3);
    for (const column of columns) {
      expect(column.map((p) => p.seq)).toEqual([...column.map((p) => p.seq)].sort((a, b) => b - a));
    }
  });

  it("balances by height, not by count", () => {
    const photos = [photo(3, 400, 1200), photo(2, 800, 400), photo(1, 800, 400)];
    const assigned = assignColumns(photos, 2, new Map());
    // the tall photo fills one column; both wide photos share the other
    expect(assigned.get("p3")).not.toBe(assigned.get("p2"));
    expect(assigned.get("p2")).toBe(assigned.get("p1"));
  });

  it("does not move existing photos when a new one arrives on top", () => {
    const first = newestFirst(1, 2, 3, 4, 5, 6);
    const before = assignColumns(first, 3, new Map());
    const after = assignColumns([photo(7), ...first], 3, before);
    for (const p of first) expect(after.get(p.id)).toBe(before.get(p.id));
    expect(after.has("p7")).toBe(true);
  });

  it("does not move existing photos when older ones are loaded below", () => {
    const first = newestFirst(5, 6, 7, 8);
    const before = assignColumns(first, 3, new Map());
    const after = assignColumns([...first, photo(4), photo(3)], 3, before);
    for (const p of first) expect(after.get(p.id)).toBe(before.get(p.id));
  });

  it("starts over when the number of columns changes", () => {
    const photos = newestFirst(1, 2, 3, 4, 5, 6);
    const three = assignColumns(photos, 3, new Map());
    const two = assignColumns(photos, 2, three);
    expect(new Set(two.values())).toEqual(new Set([0, 1]));
  });

  it("leaves the others alone when a photo is removed", () => {
    const photos = newestFirst(1, 2, 3, 4, 5, 6);
    const before = assignColumns(photos, 3, new Map());
    const remaining = photos.filter((p) => p.seq !== 4);
    const after = assignColumns(remaining, 3, before);
    for (const p of remaining) expect(after.get(p.id)).toBe(before.get(p.id));
    expect(after.has("p4")).toBe(false);
  });

  it("copes with photos that have no dimensions", () => {
    const photos: Tileable[] = [
      { id: "a", seq: 2, width: null, height: null },
      { id: "b", seq: 1, width: null, height: null },
    ];
    expect(assignColumns(photos, 2, new Map()).size).toBe(2);
  });
});