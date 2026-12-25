// The cells themselves as the count: cut out of the photo and laid on a ruler, ten to a group.

import { percent, say } from "./text.js";

const RED_FILL = 0.94; // share of a slot that a typical red cell takes up
const MAX_CUTOUT = 256; // pixels; more would never be seen at this size
/** Colour and width (as a share of the cell) of the lines along the cut, as in the photo. */
const EDGES = {
  rbc: [["#1b1424", 0.045]],
  wbc: [["#1c2fbe", 0.09], ["#fff", 0.03]],
};

function element(tag, className, ...children) {
  const made = document.createElement(tag);
  made.className = className;
  made.append(...children);
  return made;
}

/** One cell on transparent ground, cut along its outline. */
function cutOut(cell, image) {
  const [x1, y1, x2, y2] = cell.box;
  const width = x2 - x1;
  const height = y2 - y1;
  const scale = Math.min(1, MAX_CUTOUT / Math.max(width, height));
  const canvas = element("canvas", "cutout");
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  const pen = canvas.getContext("2d");
  pen.scale(scale, scale);
  pen.translate(-x1, -y1);
  const shape = new Path2D(cell.path);
  pen.clip(shape);
  pen.drawImage(image, 0, 0);
  // Half of each line falls outside the shape and is clipped away.
  for (const [colour, share] of EDGES[cell.kind]) {
    pen.strokeStyle = colour;
    pen.lineWidth = share * width;
    pen.stroke(shape);
  }
  return canvas;
}

export class Rows {
  /** `onPoint(cell or null)` is called when a cell is pointed at or focused. */
  constructor(section, onPoint) {
    this.section = section;
    this.onPoint = onPoint;
    this.buttons = new Map();
    this.build({ tens: 2, whites: 1 }, null);
    section.addEventListener("keydown", (event) => this.#moveFocus(event));
    section.addEventListener("focusin", (event) => this.#point(event.target));
    section.addEventListener("focusout", () => onPoint(null));
    section.addEventListener("pointerleave", (event) => {
      if (event.pointerType === "mouse") onPoint(null); // after a tap the cell stays lit
    });
    // A finger slides along the row, so look at what is under it rather than where it started.
    for (const type of ["pointerdown", "pointermove"]) {
      section.addEventListener(type, (event) =>
        this.#point(document.elementFromPoint(event.clientX, event.clientY)),
      );
    }
  }

  #point(target) {
    this.onPoint(target?.closest(".rows .cell")?.cell ?? null);
  }

  /** One tab stop per row; the arrow keys go from cell to cell. */
  #moveFocus(event) {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    const row = event.target.closest(".row");
    if (!step || !row) return;
    const cells = [...row.querySelectorAll(".cell")];
    const next = cells[cells.indexOf(event.target) + step];
    if (!next) return;
    event.preventDefault();
    event.target.tabIndex = -1;
    next.tabIndex = 0;
    next.focus();
  }

  /** Empty rulers, long enough for both methods and the labels. */
  build({ tens, whites }, labels) {
    this.length = { tens, whites };
    this.buttons.clear();
    this.section.style.setProperty("--tens", tens);
    this.section.style.setProperty("--whites", whites);
    this.rows = {};
    this.section.replaceChildren(
      ...["improved", "baseline"].map((method) => {
        const name = element("h2", "row-name");
        const total = element("p", "row-total");
        const reds = Array.from({ length: tens }, (_, i) => this.#ten(i + 1, labels?.rbc));
        const white = element("div", "group white", ...this.#slots(whites, 0, labels?.wbc));
        const track = element("div", "track", ...reds, white);
        track.role = "group";
        const row = element("div", `row ${method}`, element("div", "row-label", name, total), element("div", "track-frame", track));
        this.rows[method] = {
          name,
          total,
          track,
          slots: {
            rbc: reds.flatMap((group) => [...group.querySelectorAll(".slot")]),
            wbc: [...white.querySelectorAll(".slot")],
          },
        };
        return row;
      }),
    );
  }

  #ten(number, labelled) {
    const group = element("div", "group", ...this.#slots(10, (number - 1) * 10, labelled));
    if (labelled !== number * 10) group.lastChild.append(element("span", "number", String(number * 10)));
    return group;
  }

  /** The mark on the ruler sits at the end of the slot of the last labelled cell. */
  #slots(count, before, labelled) {
    return Array.from({ length: count }, (_, i) => {
      const slot = element("div", "slot");
      const place = before + i + 1;
      if (place === labelled) {
        const mark = element("span", "mark", element("span", "mark-text"));
        mark.classList.toggle("to-the-right", count === 10 && i < 4);
        mark.dataset.count = labelled;
        slot.append(mark);
      }
      return slot;
    });
  }

  /** Lay all cells down. Returns nothing: the count animates them from here. */
  fill(cells, labels, image, cellRadius) {
    const longest = (kind) =>
      Math.max(1, cells.improved[kind].length, cells.baseline[kind].length, labels?.[kind] ?? 0);
    this.build({ tens: Math.ceil(longest("rbc") / 10), whites: longest("wbc") }, labels);

    for (const [method, { slots }] of Object.entries(this.rows)) {
      const first = cells[method].rbc[0] ?? cells[method].wbc[0];
      for (const kind of ["rbc", "wbc"]) {
        cells[method][kind].forEach((cell, i) => {
          const button = element("button", `cell ${kind}`, cutOut(cell, image));
          button.classList.toggle("shared", Boolean(cell.partner));
          button.type = "button";
          button.tabIndex = cell === first ? 0 : -1;
          button.cell = cell;
          button.style.setProperty("--fill", this.#fill(cell, cellRadius));
          this.buttons.set(cell, button);
          slots[kind][i].append(button);
        });
      }
    }
  }

  /** Width in slots. All cells share one scale, so a white cell is as much larger as it really is. */
  #fill({ box, kind }, cellRadius) {
    const width = box[2] - box[0];
    const height = box[3] - box[1];
    const [widest, tallest] = kind === "wbc" ? [1.9, 1.7] : [1, 1.25];
    return Math.min((RED_FILL * width) / (2 * cellRadius), widest, (tallest * width) / height);
  }

  /** Lift a cell and, when the other method found it too, its twin. */
  lift(cell) {
    this.section.querySelectorAll(".lifted").forEach((button) => button.classList.remove("lifted"));
    for (const one of cell ? [cell, cell.partner] : []) this.buttons.get(one)?.classList.add("lifted");
  }

  /** While comparing, a label also says when the other method missed the cell. */
  translate(comparing) {
    for (const [method, { name, track }] of Object.entries(this.rows)) {
      name.textContent = say(method);
      track.ariaLabel = say(method);
    }
    for (const mark of this.section.querySelectorAll(".mark")) {
      mark.firstChild.textContent = say("labelMark", mark.dataset.count);
    }
    for (const { slots } of Object.values(this.rows)) {
      for (const kind of ["rbc", "wbc"]) {
        slots[kind].forEach((slot, i) => {
          const button = slot.querySelector(".cell");
          if (!button) return;
          const { score, method, partner } = button.cell;
          const label = say("cell", kind, i + 1, method === "improved" ? percent(score) : "");
          const only = say(method === "improved" ? "onlyNew" : "onlyOld");
          button.ariaLabel = comparing && !partner ? `${label}, ${only}` : label;
        });
      }
    }
  }

  setTotal(method, text) {
    this.rows[method].total.textContent = text;
  }
}
