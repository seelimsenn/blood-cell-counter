// The measured results as two plain tables, one per kind of cell.

import { decimal, say } from "./text.js";

const METHODS = ["rescaled", "improved"]; // the names evaluate.py gives the two methods

function element(tag, content = "", className = "") {
  const made = document.createElement(tag);
  made.append(content);
  if (className) made.className = className;
  return made;
}

function table(kind, title, methods) {
  const made = element("table", element("caption", title), kind);
  const head = made.createTHead().insertRow();
  head.append(element("td"));
  for (const name of ["baseline", "improved"]) {
    const cell = element("th", say(name));
    cell.scope = "col";
    head.append(cell);
  }
  const body = made.createTBody();
  const measures = [["recall", 2], ["precision", 2], ["f1", 2], ["count_mae", 1]];
  for (const [measure, digits] of measures) {
    const row = body.insertRow();
    const name = element("th", say(measure === "count_mae" ? "countError" : measure));
    name.scope = "row";
    row.append(name);
    const values = METHODS.map((method) => methods[method][kind][measure]);
    const best = measure === "count_mae" ? Math.min(...values) : Math.max(...values);
    const tie = decimal(values[0], digits) === decimal(values[1], digits);
    for (const method of METHODS) {
      const score = methods[method][kind];
      const better = !tie && score[measure] === best;
      const cell = element("td", decimal(score[measure], digits), better ? "better" : "");
      if (measure === "f1") {
        const [low, high] = score.f1_interval.map((end) => decimal(end, digits));
        cell.append(element("small", `${low}–${high}`));
      }
      row.append(cell);
    }
  }
  return made;
}

/** A score whose interval reads "1.00 to 1.00", which looks more certain than it is. */
function seeminglyCertain(methods) {
  for (const kind of ["rbc", "wbc"]) {
    for (const method of METHODS) {
      const { f1_interval: interval, labelled } = methods[method][kind];
      if (interval.every((end) => decimal(end, 2) === decimal(1, 2))) return { kind, labelled };
    }
  }
  return null;
}

const SVG = "http://www.w3.org/2000/svg";
const CIRCLE = "M20 4a16 16 0 1 1 0 32 16 16 0 0 1 0-32Z";
const CELL = "M22 3c9 1 16 8 15 17-1 6 1 10-5 14-7 5-16 4-22-1C5 29 2 24 4 17 6 8 13 2 22 3Z";

function glyph(d) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 40 40");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(SVG, "path");
  path.setAttribute("d", d);
  svg.append(path);
  return svg;
}

/** "Of every 100 labelled cells": the recall of both methods, large enough to read at a glance. */
function headline(methods) {
  const made = element("table", "", "found");
  const head = made.createTHead().insertRow();
  head.append(element("td"));
  for (const [name, d] of [["baseline", CIRCLE], ["improved", CELL]]) {
    const cell = element("th", glyph(d));
    cell.scope = "col";
    cell.append(say(name));
    head.append(cell);
  }
  const body = made.createTBody();
  for (const [kind, title] of [["rbc", "redPlural"], ["wbc", "whitePlural"]]) {
    const row = body.insertRow();
    row.className = kind;
    const name = element("th", say(title));
    name.scope = "row";
    row.append(name);
    for (const method of METHODS) {
      // Screen readers and print get the real number; only the one on screen counts up.
      const value = String(Math.round(100 * methods[method][kind].recall));
      const cell = element("td", element("span", value, "unseen"));
      const seen = element("span", value, "seen");
      seen.ariaHidden = "true";
      cell.append(seen);
      row.append(cell);
    }
  }
  return made;
}

/** A hundred dots per method: of what it found, the share that a label confirms. */
function precision(methods) {
  const figures = METHODS.map((method, i) => {
    const share = Math.round(100 * methods[method].rbc.precision);
    const grid = document.createElementNS(SVG, "svg");
    grid.setAttribute("viewBox", "0 0 100 100");
    grid.setAttribute("aria-hidden", "true");
    for (let k = 0; k < 100; k += 1) {
      const dot = document.createElementNS(SVG, "circle");
      dot.setAttribute("cx", 5 + 10 * (k % 10));
      dot.setAttribute("cy", 5 + 10 * Math.floor(k / 10));
      dot.setAttribute("r", 3.4);
      if (k < share) {
        dot.setAttribute("class", "matched");
        dot.style.transitionDelay = `${k * 9}ms`;
      }
      grid.append(dot);
    }
    const caption = element("figcaption", element("b", String(share)));
    caption.append(element("span", say(i ? "newShort" : "oldShort")));
    const figure = element("figure", grid);
    figure.append(caption);
    return figure;
  });
  const grids = element("div", "", "hundreds");
  grids.append(...figures);
  const watcher = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      watcher.disconnect();
      grids.classList.add("on");
    },
    { threshold: 0.6 },
  );
  watcher.observe(grids);
  const white = METHODS.map((method) => Math.round(100 * methods[method].wbc.precision));
  const made = element("div", element("h3", say("precisionTitle")), "precision");
  made.append(
    grids,
    element("p", say("precisionKey")),
    element("p", say("precisionWhite", ...white)),
    element("p", say("precisionNote")),
  );
  return made;
}

/** Count each new method's number up from the old one, the first time it comes into view. */
function countUp(table) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const rows = [...table.tBodies[0].rows].map((row) => ({
    cell: row.cells[2].lastChild,
    from: Number(row.cells[1].lastChild.textContent),
    to: Number(row.cells[2].lastChild.textContent),
  }));
  rows.forEach((r) => (r.cell.textContent = r.from));
  const watcher = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      watcher.disconnect();
      const start = performance.now();
      const step = (now) => {
        const t = Math.min(1, (now - start) / 1600);
        const eased = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
        rows.forEach((r) => (r.cell.textContent = Math.round(r.from + (r.to - r.from) * eased)));
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    },
    { threshold: 0.4 },
  );
  watcher.observe(table);
}

let drawn = ""; // what the section shows, so that it is only rebuilt when that changes

/** `report` is undefined while nobody knows, and null when nothing has been measured. */
export function drawResults(section, report) {
  if (report === undefined) return;
  const signature = `${document.documentElement.lang} ${report === null}`;
  if (signature === drawn) return;
  drawn = signature;
  if (report === null) {
    section.replaceChildren(
      element("h2", say("resultsMissing")),
      element("p", say("resultsHow")),
      element("pre", "uv run cellcount evaluate --part test"),
    );
    return;
  }
  const { all, well_labelled: well } = report;
  const f1 = (method) => decimal(well.methods[method].rbc.f1, 2); // on well-labelled photos

  // Say plainly what the large numbers leave out.
  const [low, high] = all.improved_minus_rescaled?.rbc.count_mae.interval ?? [];
  const unclear = low < 0 && high > 0;
  const honest = element("p", say(unclear ? "honestUnclear" : "honest"), "honest");

  const tables = element("div", "", "tables");
  tables.append(
    table("rbc", say("redPlural"), all.methods),
    table("wbc", say("whitePlural"), all.methods),
  );
  const notes = element("div", element("p", say("resultsMeaning")), "notes");
  if (unclear) notes.append(element("p", say("resultsUnclear")));
  const certain = seeminglyCertain(all.methods);
  if (certain) {
    const cells = say(certain.kind === "wbc" ? "white" : "red", certain.labelled);
    notes.append(element("p", say("resultsCertain", cells)));
  }
  if (well.images) {
    notes.append(element("p", say("resultsLabels", well.images, f1("rescaled"), f1("improved"))));
  }
  const details = element("details", element("summary", say("details")));
  details.append(tables, notes);

  const found = headline(all.methods);
  const [old, fresh] = METHODS.map((method) => all.methods[method]);
  const counts = ["rbc", "wbc"].map((kind) => [old[kind].labelled, old[kind].tp, fresh[kind].tp]);
  section.replaceChildren(
    element("h2", say("resultsTitle")),
    element("p", say("resultsSub", all.images), "sub"),
    found,
    element("p", `${say("foundCounts", ...counts[0])} ${say("foundWhite", ...counts[1])}`, "counts"),
    precision(all.methods),
    honest,
    details,
  );
  countUp(found);
}
