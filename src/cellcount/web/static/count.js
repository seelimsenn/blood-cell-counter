// The one authored moment: candidates appear, the wrong ones let go, and every cell that
// stays travels to its place in the row while the headline counts it. At most 2.4 seconds.

const SPREAD = 260; // ms over which the candidates appear, from the middle outwards
const APPEAR = 140;
const FADE = 200;
const LET_GO = 460; // when the rejected candidates start to fade
const FIRST_DEPARTURE = 520;
const TRAVEL = 560;
const LAST_ARRIVAL = 2360;
const LONGEST_STEP = 85;
const TRAVEL_EASING = "cubic-bezier(0.45, 0, 0.12, 1)";

export const calm = matchMedia("(prefers-reduced-motion: reduce)");

export class Count {
  #animations = [];

  /**
   * `cells` are the counted cells of the chosen method in the order of its row, `others` those
   * of the other method. `onArrival(cell)` runs as each cell reaches its slot.
   */
  constructor({ photo, rows, cells, others, rejected, onArrival }) {
    // Many cells leave in quicker succession, so that the count never takes longer.
    const longest = Math.max(cells.length, others.length);
    const room = LAST_ARRIVAL - TRAVEL - FIRST_DEPARTURE;
    const step = Math.min(LONGEST_STEP, room / Math.max(1, longest - 1));
    this.departure = (i) => FIRST_DEPARTURE + i * step;

    const lines = this.#showCandidates(photo, cells, rejected);
    this.#sendToRow(photo, rows, cells, onArrival);
    this.#fadeIntoRow(rows, others, onArrival);
    this.finished = Promise.all(this.#animations.map((animation) => animation.finished)).then(() =>
      lines.forEach((line) => line.remove()),
    );
  }

  /** The page underneath is already in its final state, so ending early is always safe. */
  #play(element, delay, duration, frames) {
    const animation = element.animate(frames, { delay, duration, fill: "backwards" });
    this.#animations.push(animation);
    return animation.finished;
  }

  /** Thin lines spread from the middle; each stays until its cell leaves or is turned down. */
  #showCandidates(photo, cells, rejected) {
    const { width, height } = photo.size;
    const candidates = [...cells, ...rejected];
    const lines = photo.drawCandidates(candidates.map((cell) => cell.path));
    candidates.forEach(({ box }, i) => {
      const x = (box[0] + box[2]) / width - 1; // -1 at the left edge, 1 at the right one
      const y = (box[1] + box[3]) / height - 1;
      const from = (SPREAD * Math.hypot(x, y)) / Math.SQRT2;
      const until = i < cells.length ? this.departure(i) : LET_GO;
      const total = until + FADE - from;
      this.#play(lines[i], from, total, {
        opacity: [0, 1, 1, 0],
        offset: [0, APPEAR / total, 1 - FADE / total, 1],
      });
    });
    return lines;
  }

  #sendToRow(photo, rows, cells, onArrival) {
    // Measure everything before anything moves, so that the browser lays the page out once.
    const cutouts = cells.map((cell) => rows.buttons.get(cell).firstChild);
    const slots = cutouts.map((cutout) => cutout.getBoundingClientRect());
    const starts = cells.map((cell) => photo.onScreen(cell.box));

    cells.forEach((cell, i) => {
      const [slot, start] = [slots[i], starts[i]];
      const move = `translate(${start.left - slot.left}px, ${start.top - slot.top}px)`;
      this.#play(photo.outlines.get(cell), this.departure(i), FADE, { opacity: [0, 1] });
      // Hidden until it leaves, or it would cover the photo before its turn.
      this.#play(cutouts[i], 0, this.departure(i), { visibility: ["hidden", "hidden"] });
      this.#play(cutouts[i], this.departure(i), TRAVEL, {
        transform: [`${move} scale(${start.width / slot.width})`, "none"],
        zIndex: [4, 4], // above the photo, which stays pinned on small screens
        easing: TRAVEL_EASING,
      }).then(() => onArrival(cell));
    });
  }

  /** The other row fills at the same pace, but only one row at a time asks to be watched. */
  #fadeIntoRow(rows, cells, onArrival) {
    cells.forEach((cell, i) => {
      const arrival = this.departure(i) + TRAVEL;
      this.#play(rows.buttons.get(cell), arrival - FADE, FADE, { opacity: [0, 1] }).then(() =>
        onArrival(cell),
      );
    });
  }

  finish() {
    this.#animations.forEach((animation) => animation.finish());
  }
}
