// The photo under the microscope: a round field of view that opens into the whole picture, the
// layer the cells are drawn on, and the change from one photo to the next.

import { DURATION } from "./morph.js";

const SVG = "http://www.w3.org/2000/svg";

export class Stage {
  #open = 0; // 0 is the round view, 1 the whole photo
  #latest = null;

  constructor(frame) {
    this.frame = frame;
    this.slide = null;
    new ResizeObserver(() => this.lens(this.#open)).observe(frame);
  }

  /** Put a new photo in place, fading over the previous one. Resolves once it has been decoded. */
  async show(url, description, animate) {
    this.#latest = url;
    const image = Object.assign(new Image(), { src: url, alt: description, draggable: false });
    await image.decode();
    if (this.#latest !== url) return false; // somebody asked for another one meanwhile
    const old = [...this.frame.querySelectorAll(".slide")];
    const slide = Object.assign(document.createElement("div"), { className: "slide" });
    const photo = Object.assign(document.createElement("div"), { className: "photo" });
    this.image = image;
    this.size = { width: image.naturalWidth, height: image.naturalHeight };
    this.layer = document.createElementNS(SVG, "svg");
    this.layer.setAttribute("viewBox", `0 0 ${this.size.width} ${this.size.height}`);
    this.layer.setAttribute("aria-hidden", "true");
    photo.append(image, this.layer);
    slide.append(photo);
    this.frame.style.setProperty("--ratio", this.size.width / this.size.height);
    this.frame.append(slide);
    this.slide = slide;
    this.lens(this.#open);
    if (old.length === 0 || !animate) old.forEach((o) => o.remove());
    else {
      await slide.animate({ opacity: [0, 1] }, { duration: DURATION, easing: "ease-in-out" }).finished;
      old.forEach((o) => o.remove());
    }
    return true;
  }

  /** Clip the photo to a circle (0), to its full rectangle (1), or to a shape on the way. */
  lens(open) {
    this.#open = open;
    const { offsetWidth: width, offsetHeight: height } = this.frame;
    if (!width || !this.size) return;
    const ratio = this.size.width / this.size.height;
    const photo = { width: Math.min(width, height * ratio) };
    photo.height = photo.width / ratio;
    const across = Math.min(width, height) * (open === 1 ? 1 : 0.96);
    // In the round view the photo is enlarged just enough to fill the circle.
    const zoom = Math.max(1, across / Math.min(photo.width, photo.height));
    const x = (width - across - (photo.width - across) * open) / 2;
    const y = (height - across - (photo.height - across) * open) / 2;
    const round = (across / 2) * (1 - open) + 4 * open;
    this.frame.style.clipPath = `inset(${y}px ${x}px round ${round}px)`;
    this.frame.style.setProperty("--zoom", zoom + (1 - zoom) * open);
    this.frame.style.setProperty("--shade", 1 - open);
  }

  /** A dashed circle as large as a red cell is taken to be, on top of the one nearest the middle. */
  showSize(radius, tracks) {
    this.layer?.querySelector(".size")?.remove();
    if (!radius) return;
    const { width, height } = this.size;
    const fromCentre = ([x, y]) => Math.hypot(x - width / 2, y - height / 2);
    const [x, y] = tracks
      .filter((t) => t.kind === "rbc" && t.fresh)
      .map((t) => t.at)
      .sort((a, b) => fromCentre(a) - fromCentre(b))[0] ?? [width / 2, height / 2];
    const circle = document.createElementNS(SVG, "circle");
    for (const [name, value] of Object.entries({ class: "size", cx: x, cy: y, r: radius })) {
      circle.setAttribute(name, value);
    }
    this.layer.append(circle);
  }
}
