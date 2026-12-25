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

/** `report` is undefined while nobody knows, and null when nothing has been measured. */
export function drawResults(section, report) {
  if (report === undefined) return;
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
  const tables = element("div", "", "tables");
  tables.append(
    table("rbc", say("redPlural"), all.methods),
    table("wbc", say("whitePlural"), all.methods),
  );
  const notes = element("div", element("p", say("resultsMeaning")), "notes");
  // A bold number reads as "better", which the data does not support if the interval of the
  // difference includes zero.
  const [low, high] = all.improved_minus_rescaled?.rbc.count_mae.interval ?? [];
  if (low < 0 && high > 0) notes.append(element("p", say("resultsUnclear")));
  const certain = seeminglyCertain(all.methods);
  if (certain) {
    const cells = say(certain.kind === "wbc" ? "white" : "red", certain.labelled);
    notes.append(element("p", say("resultsCertain", cells)));
  }
  if (well.images) {
    notes.append(element("p", say("resultsLabels", well.images, f1("rescaled"), f1("improved"))));
  }
  section.replaceChildren(element("h2", say("resultsTitle", all.images)), tables, notes);
}
