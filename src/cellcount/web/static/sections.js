// The parts of the story that scroll normally: other photos, mistakes, your own photo, the data.

import { sampleUrl } from "./api.js";
import { Morph } from "./morph.js";
import { calm, html, svg } from "./pinned.js";
import { board, cell, legend, photo } from "./scenes.js";
import { counted, curve, tracksOf } from "./shapes.js";
import { decimal, say } from "./text.js";

/** Call `run` the first time `element` is well inside the window. */
function onSight(element, run, share = 0.35) {
  const watcher = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      watcher.disconnect();
      run();
    },
    { threshold: share },
  );
  watcher.observe(element);
}

const heading = () => html("h2");
const paragraph = (className = "") => html("p", className);

/** The same switch as above, for all the small photos at once. */
function methodSwitch(onChoose) {
  const names = ["baseline", "improved"];
  const texts = names.map(() => html("span"));
  const inputs = names.map((value) =>
    Object.assign(document.createElement("input"), { type: "radio", name: "everyone", value }),
  );
  const legendText = html("legend", "unseen");
  const node = html(
    "fieldset",
    "switch",
    legendText,
    ...inputs.map((input, i) => html("label", "", input, texts[i])),
  );
  inputs.forEach((input) => input.addEventListener("change", () => onChoose(input.value)));
  inputs.forEach((input) => input.addEventListener("click", () => onChoose(input.value)));
  return {
    node,
    set: (value) => (inputs[names.indexOf(value)].checked = true),
    write() {
      legendText.textContent = say("methodChoice");
      texts[0].textContent = say("allOld");
      texts[1].textContent = say("allNew");
    },
  };
}

export function examplesSection(node, story, { open }) {
  const title = heading();
  const line = paragraph("sub");
  let method = "baseline";
  let chosen = false;
  const tiles = story.examples.map((example, place) => {
    const { id, width, height } = example;
    const layer = board(width, height);
    const tracks = tracksOf({
      baseline: { detections: example.baseline },
      improved: { detections: example.improved },
    });
    const button = html("button", "tile");
    button.type = "button";
    button.append(
      html("span", "view", html("img"), layer),
      html("span", "count"),
      html("span", "labelled"),
    );
    const [view, count, labelled] = button.children;
    Object.assign(view.firstChild, { src: sampleUrl(id), alt: "", loading: "lazy" });
    const morph = new Morph(layer, tracks, width, height, () => {});
    morph.turn(0, false);
    morph.reveal(false);
    button.addEventListener("click", () => open(place));
    return { button, morph, tracks, count, labelled, labels: example.labels };
  });

  const writeCounts = () => {
    const side = method === "improved" ? 1 : 0;
    tiles.forEach((tile, i) => {
      const { rbc, wbc } = counted(tile.tracks, () => side);
      tile.count.textContent = say("exampleCount", rbc, wbc);
      tile.labelled.textContent = say("exampleLabels", tile.labels.rbc, tile.labels.wbc);
      tile.button.ariaLabel = `${say("openExample", i + 1)}. ${tile.count.textContent}`;
    });
  };
  const choose = (value, animate = !calm.matches) => {
    chosen = true;
    if (value === method) return;
    method = value;
    control.set(value);
    tiles.forEach((tile) => tile.morph.turn(value === "improved" ? 1 : 0, animate));
    writeCounts();
  };
  const control = methodSwitch(choose);
  control.set(method);

  const grid = html("div", "grid", ...tiles.map((tile) => tile.button));
  node.replaceChildren(title, line, control.node, grid);

  // Shown once with the old circles, then left on the new edges, unless the visitor chose.
  if (calm.matches) choose("improved", false);
  else onSight(grid, () => setTimeout(() => chosen || choose("improved"), 1400), 0.4);

  return {
    write() {
      title.textContent = say("examplesTitle");
      line.textContent = say("examplesLine");
      control.write();
      writeCounts();
    },
  };
}

// --- Mistakes -------------------------------------------------------------------------------

// Three of the mistakes on the samples, as [sample, part of the photo shown, sentence].
const MISTAKES = [
  [0, [50, 140, 300, 225], "mistakeChain"],
  [2, [0, 60, 320, 240], "mistakeBlur"],
  [5, [150, 240, 300, 225], "mistakeExtra"],
];

function mistake(example, [x, y, w, h]) {
  const { id, width, height, improved, extra, missed } = example;
  const node = board(
    width,
    height,
    photo(sampleUrl(id), width, height),
    ...improved.map((d, i) => {
      const drawn = cell(d.kind, curve(d.outline));
      if (extra.includes(i)) drawn.classList.add("extra");
      return drawn;
    }),
    ...missed.map(([x1, y1, x2, y2]) => {
      const where = { x: x1, y: y1, width: x2 - x1, height: y2 - y1, rx: 6 };
      return svg(
        "g",
        { class: "missed" },
        svg("rect", { ...where, class: "casing" }),
        svg("rect", { ...where, class: "line" }),
      );
    }),
  );
  node.setAttribute("viewBox", `${x} ${y} ${w} ${h}`);
  return node;
}

/** One dot per test photo, placed by how far its red cell count is from the labels. */
function dots(counts) {
  const columns = [1, 2].map((column) => counts.map((row) => row[column] - row[0]));
  const reach = Math.max(...columns.flat().map(Math.abs));
  const stack = columns.map((values) => {
    const height = new Map();
    for (const v of values) height.set(v, (height.get(v) ?? 0) + 1);
    return Math.max(...height.values());
  });
  const step = 100 / (2 * reach + 2);
  const r = Math.min(step * 0.42, 1.1);
  return columns.map((values, row) => {
    const tall = stack[row] * 2 * r + 4;
    const used = new Map();
    const circles = values
      .map((v, i) => [v, i])
      .sort((a, b) => a[0] - b[0])
      .map(([v]) => {
        const k = used.get(v) ?? 0;
        used.set(v, k + 1);
        const dot = svg("circle", { cx: 50, cy: tall - r - 1 - k * 2 * r, r: r * 0.86 });
        dot.style.translate = "0px";
        return [dot, v * step];
      });
    const chart = svg(
      "svg",
      { viewBox: `0 0 100 ${tall}`, "aria-hidden": "true" },
      svg("path", { d: `M50 0V${tall}`, class: "zero" }),
      ...circles.map(([dot]) => dot),
    );
    const spread = () => circles.forEach(([dot, dx]) => (dot.style.translate = `${dx}px`));
    const error = values.reduce((sum, v) => sum + Math.abs(v), 0) / values.length;
    return { chart, spread, error };
  });
}

export function mistakesSection(node, story) {
  const title = heading();
  const figures = MISTAKES.map(([index, box, key]) => {
    const caption = html("figcaption");
    return { key, caption, node: html("figure", "", mistake(story.examples[index], box), caption) };
  });
  const keys = legend(
    ["solid", "legendFound"],
    ["boxed", "legendMissed"],
    ["dashed", "legendExtra"],
  );

  const plain = paragraph("strong");
  const explain = paragraph("sub");
  const rows = dots(story.counts).map((row) => {
    const name = html("h3");
    const error = paragraph();
    return { ...row, name, error_: error, node: html("div", "dot-row", name, row.chart, error) };
  });
  const ends = html("p", "ends", html("span"), html("span"));
  const plot = html("div", "plot", ...rows.map((row) => row.node), ends);

  node.replaceChildren(
    title,
    html("div", "crops", ...figures.map((f) => f.node)),
    keys.node,
    plain,
    explain,
    plot,
  );
  onSight(plot, () => rows.forEach((row) => row.spread()), 0.5);

  return {
    write() {
      title.textContent = say("mistakesTitle");
      for (const figure of figures) figure.caption.textContent = say(figure.key);
      keys.write();
      plain.textContent = say("mistakesDots");
      explain.textContent = say("dotsLine");
      rows.forEach((row, i) => {
        row.name.textContent = say(i ? "newShort" : "oldShort");
        row.error_.textContent = say("dotsError", decimal(row.error, 1));
      });
      ends.firstChild.textContent = `← ${say("dotsFewer")}`;
      ends.lastChild.textContent = `${say("dotsMore")} →`;
    },
  };
}

// --- Your own photo -------------------------------------------------------------------------

export function trySection(node, { pick, drop }) {
  const title = heading();
  const line = paragraph("sub");
  const button = html("button", "lens");
  button.type = "button";
  button.append(html("span"));
  button.addEventListener("click", pick);
  button.addEventListener("dragover", () => button.classList.add("dropping"));
  button.addEventListener("dragleave", () => button.classList.remove("dropping"));
  button.addEventListener("drop", (event) => {
    button.classList.remove("dropping");
    drop(event.dataTransfer.files[0]);
  });
  node.replaceChildren(title, button, line);
  return {
    write() {
      title.textContent = say("tryTitle");
      line.textContent = say("tryLine");
      button.firstChild.textContent = say("upload");
    },
  };
}

// --- The data -------------------------------------------------------------------------------

export function dataSection(node, story) {
  const { images, split, without_red_labels: unlabelled } = story.data;
  const title = heading();
  const total = html("p", "total", html("b", "", String(images)), html("span"));
  const [splitLine, labelLine, medical] = [paragraph("sub"), paragraph("sub"), paragraph("strong")];
  const bar = html(
    "div",
    "split",
    ...[split.train, split.val, split.test].map((n) => {
      const part = html("span", "", String(n));
      part.style.flexGrow = n;
      return part;
    }),
  );
  bar.ariaHidden = "true";
  node.replaceChildren(title, total, bar, splitLine, labelLine, medical);
  onSight(bar, () => bar.classList.add("on"), 0.8);
  return {
    write() {
      title.textContent = say("dataTitle");
      total.lastChild.textContent = say("dataPhotos");
      splitLine.textContent = say("dataSplit", split.train, split.val, split.test);
      labelLine.textContent = say("dataLabels", unlabelled);
      medical.textContent = say("dataMedical");
    },
  };
}
