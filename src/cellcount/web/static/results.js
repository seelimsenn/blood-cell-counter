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
    for (const method of METHODS) {
      const score = methods[method][kind];
      const cell = element("td", decimal(score[measure], digits));
      if (measure === "f1") {
        const [low, high] = score.f1_interval.map((end) => decimal(end, digits));
        cell.append(element("small", `${low}–${high}`));
      }
      row.append(cell);
    }
  }
  return made;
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
  if (well.images) {
    notes.append(element("p", say("resultsLabels", well.images, f1("rescaled"), f1("improved"))));
  }
  section.replaceChildren(element("h2", say("resultsTitle", all.images)), tables, notes);
}
