// A scene that stays on screen while the visitor scrolls through its steps, and the few drawing
// helpers the scenes share. Without movement each step is a still of its own.

import { say } from "./text.js";

const SVG = "http://www.w3.org/2000/svg";

export const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const flat = matchMedia("(prefers-reduced-motion: reduce), (max-height: 33rem)");

/** The same curve as --ease in the style sheet. */
export const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);

export function svg(tag, attributes = {}, ...children) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

export function html(tag, className = "", ...children) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.append(...children);
  return element;
}

/** Call `draw` with 0..1, eased, over `duration` ms. Returns a function that stops it. */
export function tween(duration, draw, animate = true, delay = 0) {
  if (!animate) {
    draw(1);
    return () => {};
  }
  let frame;
  const start = performance.now() + delay;
  const step = (now) => {
    const t = Math.min(1, Math.max(0, (now - start) / duration));
    draw(ease(t));
    if (t < 1) frame = requestAnimationFrame(step);
  };
  draw(0);
  frame = requestAnimationFrame(step);
  return () => cancelAnimationFrame(frame);
}

/** Moves the view of an <svg> to another box [x, y, width, height]. */
export function viewer(element, box) {
  let at = box;
  let stop = () => {};
  element.setAttribute("viewBox", box.join(" "));
  return (to, animate, duration = 1100) => {
    stop();
    const from = at;
    stop = tween(
      duration,
      (t) => {
        at = from.map((value, i) => value + (to[i] - value) * t);
        element.setAttribute("viewBox", at.join(" "));
      },
      animate,
    );
  };
}

/**
 * The big numbers on the right, as in the comparison above. `read(step)` gives [n, word, stain,
 * from]; without `from` a number counts on from the one that stood in its place.
 */
export function figures(read) {
  return () => {
    const node = html("div", "figures");
    node.ariaHidden = "true";
    let shown = [];
    let stops = [];
    let at = 0;
    const show = (step, animate) => {
      at = step;
      stops.forEach((stop) => stop());
      const next = read(step);
      const parts = next.map(([, word, stain]) => {
        const number = html("b");
        return { number, line: html("p", stain ? "stain" : "", number, html("span", "", word)) };
      });
      node.replaceChildren(...parts.map((part) => part.line));
      stops = next.map(([n, , , start], i) => {
        const from = start ?? shown[i] ?? 0;
        return tween(900, (t) => (parts[i].number.textContent = Math.round(from + (n - from) * t)), animate);
      });
      shown = next.map(([n]) => n);
    };
    return { node, show, write: () => show(at, false) };
  };
}

/**
 * scene: {name, count, title(), line(step), why?(step), detail(step), stage(), aside?()}
 * stage() and aside() give {node, show(step, animate), write?()}.
 */
export class Pinned {
  #parts = [];
  #step = -1;

  constructor(section, scene) {
    this.section = section;
    this.scene = scene;
  }

  mount() {
    const { scene, section } = this;
    this.#step = -1;
    this.#parts = [];
    section.classList.toggle("stills", flat.matches);
    const heading = html("h2");
    this.heading = heading;
    if (flat.matches) {
      const stills = Array.from({ length: scene.count }, (_, k) => {
        const part = this.#part(k);
        part.stage.show(k, false);
        part.aside?.show(k, false);
        return html("div", "still", part.says, part.board, ...(part.aside ? [part.aside.node] : []));
      });
      section.replaceChildren(heading, ...stills);
    } else {
      const part = this.#part(null);
      this.ticks = Array.from({ length: scene.count }, (_, k) => {
        const button = html("button", "", html("span"));
        button.type = "button";
        button.addEventListener("click", () => this.go(k));
        return button;
      });
      part.says.prepend(heading);
      const pin = html("div", "pin", part.says, part.board);
      if (part.aside) pin.append(part.aside.node);
      this.stepName = html("p");
      if (scene.count > 1) pin.append(html("div", "ticks", this.stepName, ...this.ticks));
      this.pin = pin;
      section.replaceChildren(pin);
      section.style.setProperty("--steps", scene.count - 1);
    }
    this.write();
    this.update();
  }

  /** Text and pictures of one step; `fixed` is its number in a still, null in the pinned scene. */
  #part(fixed) {
    const { scene } = this;
    const stage = scene.stage();
    const aside = scene.aside?.();
    const lines = Array.from({ length: fixed === null ? scene.count : 1 }, () =>
      html("div", "sentence", html("p"), ...(scene.why ? [html("p", "why")] : [])),
    );
    const summary = html("summary");
    const detail = html("p");
    const says = html("div", "tells", html("div", "sentences", ...lines));
    if (scene.detail) says.append(html("details", "", summary, detail));
    const board = html("div", "board", stage.node);
    const part = { fixed, stage, aside, lines, summary, detail, says, board };
    this.#parts.push(part);
    return part;
  }

  write() {
    if (!this.heading) return;
    const { scene } = this;
    this.heading.textContent = scene.title();
    for (const part of this.#parts) {
      part.lines.forEach((line, i) => {
        const step = part.fixed ?? i;
        line.firstChild.textContent = scene.line(step);
        if (scene.why) line.lastChild.textContent = scene.why(step);
      });
      part.summary.textContent = say("technical");
      if (scene.detail) part.detail.textContent = scene.detail(part.fixed ?? Math.max(0, this.#step));
      part.aside?.write?.();
      part.stage.write?.();
    }
    this.ticks?.forEach((button, k) => (button.ariaLabel = say("stepOf", k + 1, scene.count)));
    if (this.ticks && this.#step >= 0) this.stepName.textContent = say("stepOf", this.#step + 1, scene.count);
  }

  /** Scroll to a step. */
  go(k) {
    const { top, height } = this.section.getBoundingClientRect();
    const room = height - this.pin.offsetHeight;
    scrollTo({ top: scrollY + top + (room * (k + 0.5)) / this.scene.count, behavior: "smooth" });
  }

  /** Show the step the page is scrolled to, once the scene is in view. */
  update() {
    if (flat.matches || !this.pin) return;
    const { top, bottom, height } = this.section.getBoundingClientRect();
    if (top > innerHeight * 0.55 || bottom < 0) return;
    const room = height - this.pin.offsetHeight;
    const step = Math.max(0, Math.min(this.scene.count - 1, Math.floor((-top / room) * this.scene.count)));
    if (step === this.#step) return;
    this.#step = step;
    const [part] = this.#parts;
    const animate = !calm.matches;
    part.lines.forEach((line, i) => line.classList.toggle("now", i === step));
    this.stepName.textContent = say("stepOf", step + 1, this.scene.count);
    this.ticks.forEach((button, k) => (button.ariaCurrent = k === step ? "step" : null));
    if (this.scene.detail) part.detail.textContent = this.scene.detail(step);
    part.stage.show(step, animate);
    part.aside?.show(step, animate);
  }
}
