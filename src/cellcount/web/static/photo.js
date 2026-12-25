// The photo under the microscope: the picture, the outlines over it, and the slide change.

const SVG = "http://www.w3.org/2000/svg";
const SLIDE = { duration: 560, easing: "cubic-bezier(0.6, 0, 0.1, 1)" };

function svg(tag, attributes = {}, ...children) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

/** White under ink for red cells. White cells get a double blue line, so shape tells them apart. */
function outline(cell) {
  const strokes = cell.kind === "wbc" ? ["casing", "line", "core"] : ["casing", "line"];
  return svg(
    "g",
    { class: `outline ${cell.kind}` },
    ...strokes.map((stroke) => svg("path", { class: stroke, d: cell.path })),
  );
}

export class Photo {
  constructor(stage) {
    this.stage = stage;
    this.slide = null;
    this.latest = null; // address of the photo asked for last
  }

  /** Put a new photo in place. It comes from the right (1) or the left (-1); 0 means no move. */
  async show(url, description, direction) {
    this.latest = url;
    const image = Object.assign(new Image(), { src: url, alt: description, draggable: false });
    await image.decode();
    if (this.latest !== url) return; // somebody was faster and asked for another one
    const old = this.slide;
    this.slide = Object.assign(document.createElement("div"), { className: "slide" });
    this.slide.append(image);
    this.slide.style.setProperty("--ratio", image.naturalWidth / image.naturalHeight);
    this.image = image;
    this.size = { width: image.naturalWidth, height: image.naturalHeight };
    this.overlay = null;
    if (old) old.after(this.slide);
    else this.stage.prepend(this.slide);
    if (!old || direction === 0) {
      old?.remove();
      return;
    }
    // It may still be moving itself, so it leaves from wherever it is.
    const { transform } = getComputedStyle(old);
    old.animate({ transform: [transform, `translateX(${-direction * 100}%)`] }, SLIDE);
    const arrival = this.slide.animate(
      { transform: [`translateX(${direction * 100}%)`, "none"] },
      SLIDE,
    );
    await arrival.finished;
    old.remove();
  }

  #layer(name, ...children) {
    const viewBox = `0 0 ${this.size.width} ${this.size.height}`;
    const layer = svg("svg", { class: `layer ${name}`, viewBox, "aria-hidden": "true" }, ...children);
    this.slide.append(layer);
    return layer;
  }

  /** Draw the outlines of both methods. Style sheets decide which of them can be seen. */
  draw(cells) {
    this.slide.querySelectorAll(".layer").forEach((layer) => layer.remove());
    this.outlines = new Map();
    for (const method of ["baseline", "improved"]) {
      const layer = this.#layer(method);
      for (const cell of [...cells[method].rbc, ...cells[method].wbc]) {
        const drawn = outline(cell);
        drawn.cell = cell;
        this.outlines.set(cell, drawn);
        layer.append(drawn);
      }
    }
    this.veil = svg("path", { class: "veil", "fill-rule": "evenodd" });
    this.spot = svg("g", { class: "spot" });
    this.ruler = svg("g", { class: "size-circle" }, svg("circle", { class: "casing" }), svg("circle", { class: "line" }));
    this.overlay = this.#layer("overlay", this.veil, this.spot, this.ruler);
  }

  /** Thin lines around everything a method considered, for the start of the count. */
  drawCandidates(paths) {
    const candidates = paths.map((d) => svg("path", { class: "candidate", d }));
    this.overlay.append(...candidates);
    return candidates;
  }

  /** Let the rest of the photo sink into the page so that one cell stands out. */
  light(cell) {
    if (!this.overlay) return;
    this.overlay.classList.toggle("lit", Boolean(cell));
    if (!cell) return;
    const { width, height } = this.size;
    this.veil.setAttribute("d", `M0 0H${width}V${height}H0Z${cell.path}`);
    this.spot.replaceChildren(outline(cell));
  }

  /** Show how large a red cell is taken to be, laid over a real one when there is one. */
  showSize(radius, cells) {
    const { width, height } = this.size;
    const middle = (cell) => [(cell.box[0] + cell.box[2]) / 2, (cell.box[1] + cell.box[3]) / 2];
    const fromCentre = ([x, y]) => Math.hypot(x - width / 2, y - height / 2);
    const [x, y] = cells.map(middle).sort((a, b) => fromCentre(a) - fromCentre(b))[0] ?? [width / 2, height / 2];
    for (const circle of this.ruler.children) {
      for (const [name, value] of Object.entries({ cx: x, cy: y, r: radius })) circle.setAttribute(name, value);
    }
  }

  /** Where a box of the photo is on the screen right now. */
  onScreen([x1, y1, x2, y2]) {
    const frame = this.image.getBoundingClientRect();
    const scale = frame.width / this.size.width;
    return {
      left: frame.left + x1 * scale,
      top: frame.top + y1 * scale,
      width: (x2 - x1) * scale,
      height: (y2 - y1) * scale,
    };
  }
}
