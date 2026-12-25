// Checks of the shape geometry behind the morph. Run by tests/test_shapes.py.
import assert from "node:assert/strict";

import { align, centroid, counted, resample, tracksOf } from "../src/cellcount/web/static/shapes.js";

const circle = (cx, cy, r, n, start = 0, turn = 1) =>
  Array.from({ length: n }, (_, i) => {
    const a = start + (turn * 2 * Math.PI * i) / n;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  });
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

// Points are spread evenly, however unevenly the outline was drawn.
const square = [[0, 0], [1, 0], [2, 0], [10, 0], [10, 10], [0, 10]];
const even = resample(square, 40);
assert.equal(even.length, 40);
even.forEach((point, i) => assert.ok(Math.abs(distance(point, even[(i + 1) % 40]) - 1) < 1e-6));

// However the second outline starts and whichever way it runs, no point travels round the cell.
const from = resample(circle(50, 50, 20, 48), 72);
for (const [start, turn] of [[2.5, 1], [4, -1], [0, -1]]) {
  const to = align(from, resample(circle(58, 47, 22, 30, start, turn), 72));
  const [a, b] = [centroid(from), centroid(to)];
  from.forEach((p, i) => {
    const moved = distance([p[0] - a[0], p[1] - a[1]], [to[i][0] - b[0], to[i][1] - b[1]]);
    assert.ok(moved < 3, `point ${i} moved ${moved} with start ${start}, turn ${turn}`);
  });
}

// Cells both methods found become one shape that changes; the others appear or vanish.
const cell = (kind, x) => ({ kind, box: [x, 0, x + 20, 20], outline: circle(x + 10, 10, 10, 24) });
const tracks = tracksOf({
  baseline: { detections: [cell("rbc", 0), cell("rbc", 200)] },
  improved: { detections: [cell("rbc", 2), cell("wbc", 100), cell("rbc", 300)] },
});
const shape = (t) => `${t.kind}:${t.old ? "old" : ""}${t.fresh ? "new" : ""}`;
assert.deepEqual(tracks.map(shape).sort(), ["rbc:new", "rbc:old", "rbc:oldnew", "wbc:new"]);

// The number on screen is what is drawn: old counts at 0, new counts at 1.
assert.deepEqual(counted(tracks, () => 0), { rbc: 2, wbc: 0 });
assert.deepEqual(counted(tracks, () => 1), { rbc: 2, wbc: 1 });
