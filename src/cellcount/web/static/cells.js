// Turns the server's answer into the cells the page draws, in the order they are laid down.

const SAME_CELL_IOU = 0.5;

function overlap(a, b) {
  const width = Math.min(a[2], b[2]) - Math.max(a[0], b[0]);
  const height = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
  if (width <= 0 || height <= 0) return 0;
  const area = (box) => (box[2] - box[0]) * (box[3] - box[1]);
  return (width * height) / (area(a) + area(b) - width * height);
}

/** Link cells that both methods found, best overlap first. */
function linkPartners(fresh, old) {
  const pairs = [];
  for (const a of fresh) {
    for (const b of old) {
      const iou = a.kind === b.kind ? overlap(a.box, b.box) : 0;
      if (iou >= SAME_CELL_IOU) pairs.push({ a, b, iou });
    }
  }
  pairs.sort((p, q) => q.iou - p.iou);
  for (const { a, b } of pairs) {
    if (!a.partner && !b.partner) [a.partner, b.partner] = [b, a];
  }
}

/** A smooth closed curve through the middles of the polygon's sides. */
export function curve(points) {
  const middle = ([ax, ay], [bx, by]) => `${(ax + bx) / 2} ${(ay + by) / 2}`;
  const next = (i) => points[(i + 1) % points.length];
  const start = middle(points.at(-1), points[0]);
  return `M${start}${points.map((p, i) => `Q${p[0]} ${p[1]} ${middle(p, next(i))}`).join("")}Z`;
}

const centreX = (cell) => (cell.box[0] + cell.box[2]) / 2;

/**
 * Cells per method. Cells both methods found come first and in the same order, so the same
 * cell lies in the same slot of both rows and what sticks out at the end is the difference.
 */
export function arrange(methods) {
  const read = (method) =>
    methods[method].detections.map((d) => ({ ...d, method, path: curve(d.outline), partner: null }));
  const improved = read("improved");
  const baseline = read("baseline");
  linkPartners(improved, baseline);

  const position = (cell) => centreX(cell.method === "baseline" && cell.partner ? cell.partner : cell);
  const inOrder = (cells, kind) =>
    cells
      .filter((cell) => cell.kind === kind)
      .sort((a, b) => !a.partner - !b.partner || position(a) - position(b));
  const byKind = (cells) => ({ rbc: inOrder(cells, "rbc"), wbc: inOrder(cells, "wbc") });
  return { improved: byKind(improved), baseline: byKind(baseline) };
}
