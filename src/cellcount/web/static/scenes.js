// The pictures of the story: what each pinned scene draws. Everything drawn comes from story.json
// and its maps, which `cellcount explain` writes from the method's own intermediate results.

import { sampleUrl } from "./api.js";
import { figures, html, svg, tween, viewer } from "./pinned.js";
import { centroid, curve } from "./shapes.js";
import { say } from "./text.js";

let masks = 0; // ids have to differ between the copies a still page makes

const photo = (href, width, height, name = "") =>
  svg("image", { href, width, height, preserveAspectRatio: "none", class: name });

const board = (width, height, ...children) =>
  svg("svg", { viewBox: `0 0 ${width} ${height}`, "aria-hidden": "true" }, ...children);

/** An outline drawn as on the large photo above: ink over white. */
function cell(kind, d) {
  return svg(
    "g",
    { class: `cell ${kind}` },
    svg("path", { d, class: "casing" }),
    svg("path", { d, class: "line" }),
  );
}

/** A box of the photo's proportions around the points, `wide` times their width. */
function around(points, width, height, wide) {
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const size = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
  const w = Math.min(width, size * wide);
  const h = (w * height) / width;
  const [x, y] = centroid(points);
  return [
    Math.max(0, Math.min(width - w, x - w / 2)),
    Math.max(0, Math.min(height - h, y - h / 2)),
    w,
    h,
  ];
}

const overlay = (name) => svg("g", { class: `layer ${name}` });

// --- What is on the photo -------------------------------------------------------------------

export function cellsScene(story) {
  const { id, width, height } = story.steps;
  const found = story.examples.find((e) => e.id === id).improved;
  const of = (kind) => found.filter((d) => d.kind === kind);
  const [white] = of("wbc");

  const stage = () => {
    const full = [0, 0, width, height];
    const dims = [of("rbc"), of("wbc"), found].map((cells) => {
      const mask = `mask${(masks += 1)}`;
      const holes = svg(
        "mask",
        { id: mask },
        svg("rect", { width, height, fill: "white" }),
        ...cells.map((d) => svg("path", { d: curve(d.outline), fill: "black" })),
      );
      const shade = svg("rect", { width, height, class: "dim", mask: `url(#${mask})` });
      const layer = overlay("focus");
      layer.append(holes, shade, ...cells.map((d) => cell(d.kind, curve(d.outline))));
      return layer;
    });
    const node = board(width, height, photo(sampleUrl(id), width, height), ...dims);
    const move = viewer(node, full);
    return {
      node,
      show(step, animate) {
        dims.forEach((layer, i) => layer.classList.toggle("on", i === step));
        move(step === 1 && white ? around(white.outline, width, height, 2.6) : full, animate);
      },
    };
  };

  const aside = figures((step) => {
    const red = [of("rbc").length, say("redWord", of("rbc").length)];
    const other = [of("wbc").length, say("whiteWord", of("wbc").length), true];
    return [[red], [other], [red, other]][step];
  });

  return {
    name: "sceneCells",
    count: 3,
    title: () => say("cellsTitle"),
    line: (k) => say("cellsLines")[k],
    detail: () => say("cellsDetail"),
    stage,
    aside,
  };
}

// --- Where circles fail ---------------------------------------------------------------------

// Places where the old method's circle is plainly wrong, as [sample, part of the photo shown].
const FAILURES = [
  [3, [0, 180, 240, 180]], // two overlapping cells
  [4, [130, 195, 240, 180]], // a long cell
  [4, [296, 185, 300, 225]], // a white cell
];

function legend(...entries) {
  const node = html("ul", "legend");
  const write = () =>
    node.replaceChildren(...entries.map(([name, key]) => html("li", name, say(key))));
  return { node, show: write, write };
}

export function circleScene(story) {
  const stage = () => {
    const views = FAILURES.map(([index, box]) => {
      const example = story.examples[index];
      const { id, width, height } = example;
      const circles = example.baseline.map(({ box: [x1, y1, x2, y2] }) =>
        svg("circle", {
          cx: (x1 + x2) / 2,
          cy: (y1 + y2) / 2,
          r: Math.max(x2 - x1, y2 - y1) / 2,
          pathLength: 1,
          class: "old",
          "stroke-width": box[2] / 190,
        }),
      );
      const edges = example.improved.map((d) =>
        svg("path", {
          d: curve(d.outline),
          pathLength: 1,
          class: `new ${d.kind}`,
          "stroke-width": box[2] / 190,
        }),
      );
      const node = board(width, height, photo(sampleUrl(id), width, height), ...circles, ...edges);
      return { node, box, move: viewer(node, [0, 0, width, height]) };
    });
    const node = html("div", "cases", ...views.map((v) => v.node));
    return {
      node,
      show(step, animate) {
        views.forEach((view, i) => {
          view.node.classList.toggle("on", i === step);
          if (i === step) view.move(view.box, animate, 1400);
        });
      },
    };
  };
  return {
    name: "sceneCircle",
    count: FAILURES.length,
    title: () => say("circleTitle"),
    line: (k) => say("circleLines")[k],
    why: (k) => say("circleWhys")[k],
    detail: () => say("circleDetail"),
    stage,
    aside: () => legend(["dashed", "legendCircle"], ["solid", "legendEdge"]),
  };
}

// --- How the new method works ---------------------------------------------------------------

export function howScene(story) {
  const { id, width, height, edges, candidates, star } = story.steps;
  const kept = candidates.filter((c) => c[3] === "kept");

  const stage = () => {
    const dye = photo("story/dye.jpg", width, height, "layer dye");
    const purple = photo("story/purple.jpg", width, height, "layer purple");
    const votes = photo("story/votes.jpg", width, height, "layer votes");

    const dashes = svg("path", { class: "layer dashes" });
    const drawDashes = (t) => {
      const d = edges.map(([x1, y1, x2, y2]) => {
        const x = x1 + (x2 - x1) * t;
        const y = y1 + (y2 - y1) * t;
        return `M${x1} ${y1}L${x.toFixed(0)} ${y.toFixed(0)}`;
      });
      dashes.setAttribute("d", d.join(""));
    };

    const maybe = overlay("candidates");
    const paths = candidates.map(([outline, , , fate]) => {
      const path = svg("path", { d: curve(outline), class: fate });
      path.style.transitionDelay = `${Math.round((centroid(outline)[0] / width) * 700)}ms`;
      return path;
    });
    maybe.append(...paths);

    const rays = overlay("rays");
    const spokes = star.points.map(([x, y], i) => {
      const [cx, cy] = star.centre;
      const spoke = svg("line", { x1: cx, y1: cy, x2: x, y2: y });
      const dot = svg("path", { d: `M${x} ${y}h0.01`, class: "dot" });
      for (const part of [spoke, dot]) part.style.transitionDelay = `${900 + i * 25}ms`;
      rays.append(spoke, dot);
      return spoke;
    });
    const trace = svg("path", {
      d: spokes.length ? curve(star.points) : "",
      class: "trace",
      pathLength: 1,
    });
    rays.append(trace);

    const final = overlay("final");
    final.append(...kept.map(([outline, kind]) => cell(kind, curve(outline))));

    const node = board(
      width,
      height,
      photo(sampleUrl(id), width, height),
      dye,
      purple,
      votes,
      dashes,
      maybe,
      rays,
      final,
    );
    node.classList.add("how");
    const full = [0, 0, width, height];
    const move = viewer(node, full);
    let stop = () => {};
    return {
      node,
      show(step, animate) {
        node.dataset.step = step;
        stop();
        stop = tween(1100, drawDashes, animate && step === 2, 300);
        const close = step === 4 && star.points.length;
        move(close ? around(star.points, width, height, 2.4) : full, animate, 1200);
      },
    };
  };

  const aside = figures((step) => {
    if (step === 3) return [[candidates.length, say("candidateWord")]];
    if (step === 4) return [[star.points.length, say("directionWord"), false, 0]];
    // counted down from all candidates, as the outlines fade
    if (step === 5) return [[kept.length, say("keptWord", candidates.length), false, candidates.length]];
    return [];
  });

  return {
    name: "sceneHow",
    count: 6,
    title: () => say("howTitle"),
    line: (k) => say("howLines")[k],
    why: (k) => {
      const of = (fate) => candidates.filter((c) => c[3] === fate).length;
      return k < 5 ? say("howWhys")[k] : say("howWhyLast", candidates.length, of("copy"), of("doubt"));
    },
    detail: (k) => say("howDetails")[k],
    stage,
    aside,
  };
}

// --- What the classifier relies on ----------------------------------------------------------

const SHOWN = 4; // the families the scene points at, strongest first

/** Draws on a found cell the part that a family of measurements looks at. */
function region(family, story, white) {
  const { width, height, star } = story.steps;
  const [cx, cy] = star.centre;
  const radius =
    star.points.reduce((sum, [x, y]) => sum + Math.hypot(x - cx, y - cy), 0) / star.points.length;
  const grown = (factor) =>
    curve(star.points.map(([x, y]) => [cx + (x - cx) * factor, cy + (y - cy) * factor]));
  const layer = overlay("region");
  const band = (inner, outer) =>
    svg("path", { d: grown(outer) + grown(inner), class: "band", "fill-rule": "evenodd" });
  if (family === "around") layer.append(band(1.12, 1.45), cell("rbc", grown(1)));
  else if (family === "edge") layer.append(band(0.93, 1.07), cell("rbc", grown(1)));
  else if (family === "rim") layer.append(band(0.62, 0.95), cell("rbc", grown(1)));
  else if (family === "centre") {
    layer.append(svg("path", { d: grown(0.4), class: "band" }), cell("rbc", grown(1)));
  } else if (family === "size") {
    const across = svg("path", { d: `M${cx - radius} ${cy}H${cx + radius}`, class: "measure" });
    layer.append(cell("rbc", grown(1)), across);
  } else if (family === "shape") {
    const round = svg("circle", { cx, cy, r: radius, class: "measure" });
    layer.append(cell("rbc", grown(1)), round);
  } else if (family === "purple") {
    // the map of purple says something only where there is purple: on the white cell
    const map = photo("story/purple.jpg", width, height, "tint");
    layer.append(map, ...(white ? [cell("wbc", curve(white.outline))] : []));
  } else if (family === "votes") {
    layer.append(photo("story/votes.jpg", width, height), cell("rbc", grown(1)));
  } else layer.append(cell("rbc", grown(1)));
  return layer;
}

export function featuresScene(story) {
  const { id, width, height, star } = story.steps;
  const families = Object.entries(story.importance);
  const largest = Math.max(...families.map(([, drop]) => drop), 1e-6);

  const white = story.examples.find((e) => e.id === id).improved.find((d) => d.kind === "wbc");
  const onStar = around(star.points, width, height, 2.4);
  const boxOf = (family) =>
    family === "purple" && white ? around(white.outline, width, height, 1.8) : onStar;

  const stage = () => {
    const shown = families.slice(0, SHOWN).map(([family]) => family);
    const layers = shown.map((family) => region(family, story, white));
    const node = board(width, height, photo(sampleUrl(id), width, height), ...layers);
    const move = viewer(node, boxOf(shown[0]));
    return {
      node,
      show(step, animate) {
        layers.forEach((layer, i) => layer.classList.toggle("on", i === step));
        move(boxOf(shown[step]), animate);
      },
    };
  };

  const aside = () => {
    const rows = families.map(([family, drop]) => {
      const name = html("span");
      const bar = html("i");
      bar.style.width = `${Math.max(1, (100 * drop) / largest)}%`;
      return { family, name, node: html("li", "", name, bar) };
    });
    const node = html("ul", "bars", ...rows.map((row) => row.node));
    const write = () =>
      rows.forEach((row) => (row.name.textContent = say("featureNames")[row.family]));
    return {
      node,
      write,
      show(step) {
        write();
        node.classList.add("grown");
        rows.forEach((row, i) => row.node.classList.toggle("on", i === step));
      },
    };
  };

  return {
    name: "sceneFeatures",
    count: SHOWN,
    title: () => say("featuresTitle"),
    line: (k) => say("featureLines")[families[k][0]],
    why: (k) =>
      say(
        "featureWhy",
        Math.round(100 * story.model_score),
        Math.round(100 * (story.model_score - families[k][1])),
      ),
    detail: () => say("featuresDetail"),
    stage,
    aside,
  };
}

export { board, cell, legend, photo };
