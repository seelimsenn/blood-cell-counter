// Geometry of the morph: the old method's circle and the new method's outline of the same cell,
// brought into a form where one can flow into the other.

export const POINTS = 72;
const SAME_CELL_IOU = 0.5;

const distance = ([ax, ay], [bx, by]) => Math.hypot(ax - bx, ay - by);

export function centroid(points) {
  let [x, y] = [0, 0];
  for (const point of points) [x, y] = [x + point[0], y + point[1]];
  return [x / points.length, y / points.length];
}

/** `count` points evenly spaced along the closed polygon. */
export function resample(points, count = POINTS) {
  const lengths = points.map((p, i) => distance(p, points[(i + 1) % points.length]));
  const step = lengths.reduce((a, b) => a + b, 0) / count;
  const out = [];
  let side = 0;
  let before = 0; // length of the sides already passed
  for (let i = 0; i < count; i += 1) {
    while (side < points.length - 1 && before + lengths[side] < i * step) before += lengths[side++];
    const [a, b] = [points[side], points[(side + 1) % points.length]];
    const share = lengths[side] ? (i * step - before) / lengths[side] : 0;
    out.push([a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share]);
  }
  return out;
}

/** Twice the signed area: the sign says which way round the points run. */
function area(points) {
  return points.reduce((sum, [x, y], i) => {
    const [nx, ny] = points[(i + 1) % points.length];
    return sum + x * ny - nx * y;
  }, 0);
}

/**
 * `to` renumbered so that point i of `from` has the least far to go to point i of `to`,
 * ignoring that the two shapes may sit in different places. Without this the outline would
 * twist or fold over itself on the way.
 */
export function align(from, to) {
  const turned = Math.sign(area(from)) === Math.sign(area(to)) ? to : [...to].reverse();
  const [a, b] = [centroid(from), centroid(turned)];
  let best = { cost: Infinity, offset: 0 };
  for (let offset = 0; offset < turned.length; offset += 1) {
    let cost = 0;
    for (let i = 0; i < from.length && cost < best.cost; i += 1) {
      const p = turned[(i + offset) % turned.length];
      cost += (from[i][0] - a[0] - p[0] + b[0]) ** 2 + (from[i][1] - a[1] - p[1] + b[1]) ** 2;
    }
    if (cost < best.cost) best = { cost, offset };
  }
  return from.map((_, i) => turned[(i + best.offset) % turned.length]);
}

export const mix = (from, to, t) =>
  from.map(([x, y], i) => [x + (to[i][0] - x) * t, y + (to[i][1] - y) * t]);

export function scaled(points, [cx, cy], factor) {
  return points.map(([x, y]) => [cx + (x - cx) * factor, cy + (y - cy) * factor]);
}

/** A smooth closed curve through the middles of the polygon's sides, as an SVG path. */
export function curve(points) {
  const middle = ([ax, ay], [bx, by]) => `${((ax + bx) / 2).toFixed(1)} ${((ay + by) / 2).toFixed(1)}`;
  const start = middle(points.at(-1), points[0]);
  const sides = points.map(
    (p, i) => `Q${p[0].toFixed(1)} ${p[1].toFixed(1)} ${middle(p, points[(i + 1) % points.length])}`,
  );
  return `M${start}${sides.join("")}Z`;
}

function overlap(a, b) {
  const width = Math.min(a[2], b[2]) - Math.max(a[0], b[0]);
  const height = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
  if (width <= 0 || height <= 0) return 0;
  const size = (box) => (box[2] - box[0]) * (box[3] - box[1]);
  return (width * height) / (size(a) + size(b) - width * height);
}

/**
 * One track per cell on screen: {kind, old, fresh, at}. `old` and `fresh` are the outlines of the
 * two methods, aligned with each other; one of them is missing if only one method found the cell.
 */
export function tracksOf({ baseline, improved }) {
  const pairs = [];
  improved.detections.forEach((a, i) => {
    baseline.detections.forEach((b, j) => {
      const iou = a.kind === b.kind ? overlap(a.box, b.box) : 0;
      if (iou >= SAME_CELL_IOU) pairs.push({ i, j, iou });
    });
  });
  const partner = new Map();
  const taken = new Set();
  for (const { i, j } of pairs.sort((p, q) => q.iou - p.iou)) {
    if (partner.has(i) || taken.has(j)) continue;
    partner.set(i, j);
    taken.add(j);
  }

  const track = (kind, old, fresh) => {
    const before = old && resample(old.outline);
    const after = fresh && resample(fresh.outline);
    return {
      kind,
      old: before,
      fresh: before && after ? align(before, after) : after,
      at: centroid(after ?? before),
    };
  };
  return [
    ...improved.detections.map((d, i) => track(d.kind, baseline.detections[partner.get(i)], d)),
    ...baseline.detections.filter((_, j) => !taken.has(j)).map((d) => track(d.kind, d, undefined)),
  ];
}

/** The cells drawn when each track stands at `side(track)`, from 0 (old) to 1 (new). */
export function counted(tracks, side) {
  const total = { rbc: 0, wbc: 0 };
  for (const track of tracks) {
    const past = side(track) >= 0.5;
    if ((track.old && track.fresh) || (past ? track.fresh : track.old)) total[track.kind] += 1;
  }
  return total;
}
