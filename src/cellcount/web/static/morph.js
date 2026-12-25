// Draws the cells over the photo and moves them between the two methods. One curve and one pair of
// durations for everything, so that the page speaks a single movement language.

import { centroid, counted, curve, mix, scaled } from "./shapes.js";

const SVG = "http://www.w3.org/2000/svg";
export const DURATION = 900; // one cell's change
export const WAVE = 800; // how long the change takes to cross the photo

/** The same curve as --ease in the style sheet: cubic-bezier(0.65, 0, 0.35, 1). */
const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);

/** A value on its way from one number to another. */
const still = (value) => ({ from: value, to: value, start: 0, duration: 0 });
const valueAt = ({ from, to, start, duration }, now) =>
  duration ? from + (to - from) * ease(Math.min(1, Math.max(0, (now - start) / duration))) : to;
const resting = ({ start, duration }, now) => now >= start + duration;

export class Morph {
  #frame = null;

  /** `onCount` is told how many cells are on screen, each time that may have changed. */
  constructor(layer, tracks, width, height, onCount) {
    this.size = { width, height };
    this.onCount = onCount;
    this.states = tracks.map((track) => {
      const group = document.createElementNS(SVG, "g");
      group.setAttribute("class", `cell ${track.kind}`);
      const casing = document.createElementNS(SVG, "path");
      casing.setAttribute("class", "casing");
      const line = document.createElementNS(SVG, "path");
      line.setAttribute("class", "line");
      group.append(casing, line);
      layer.append(group);
      return { track, group, casing, line, side: still(1), presence: still(0) };
    });
    this.#draw(performance.now());
  }

  /** Let the cells appear one after another, from the middle of the photo outwards. */
  reveal(animate) {
    const { width, height } = this.size;
    const far = Math.hypot(width, height) / 2;
    const now = performance.now();
    for (const state of this.states) {
      const [x, y] = state.track.at;
      const delay = (Math.hypot(x - width / 2, y - height / 2) / far) * WAVE * 1.5;
      state.presence = animate ? { from: 0, to: 1, start: now + delay, duration: DURATION } : still(1);
    }
    this.#run();
  }

  /** Change to the old method (0) or the new one (1), as a wave from left to right. */
  turn(side, animate) {
    const now = performance.now();
    for (const state of this.states) {
      const delay = (state.track.at[0] / this.size.width) * WAVE;
      state.side = animate
        ? { from: valueAt(state.side, now), to: side, start: now + delay, duration: DURATION }
        : still(side);
    }
    this.#run();
  }

  stop() {
    cancelAnimationFrame(this.#frame);
  }

  #run() {
    cancelAnimationFrame(this.#frame);
    const step = (now) => {
      this.#draw(now);
      const moving = this.states.some((s) => !resting(s.side, now) || !resting(s.presence, now));
      if (moving) this.#frame = requestAnimationFrame(step);
    };
    step(performance.now());
  }

  #draw(now) {
    for (const state of this.states) {
      const { track, group } = state;
      const side = valueAt(state.side, now);
      const presence = valueAt(state.presence, now);
      const key = `${side.toFixed(4)} ${presence.toFixed(4)}`;
      if (key === state.drawn) continue;
      state.drawn = key;

      let points;
      let alpha = 1;
      if (track.old && track.fresh) points = mix(track.old, track.fresh, side);
      else {
        // Found by one method only: it opens from, or closes into, its centre.
        alpha = track.fresh ? side : 1 - side;
        const shape = track.fresh ?? track.old;
        points = scaled(shape, centroid(shape), alpha);
      }
      const d = curve(scaled(points, track.at, 0.92 + 0.08 * presence));
      state.casing.setAttribute("d", d);
      state.line.setAttribute("d", d);
      group.style.opacity = Math.min(1, alpha * 1.5) * presence;
    }
    const sides = new Map(); // of the cells that can be seen by now
    for (const { track, side, presence } of this.states) {
      if (valueAt(presence, now) >= 0.5) sides.set(track, valueAt(side, now));
    }
    this.onCount(counted([...sides.keys()], (track) => sides.get(track)));
  }
}
