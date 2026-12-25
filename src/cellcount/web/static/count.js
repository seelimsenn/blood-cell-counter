// The one authored moment: candidates appear, the wrong ones let go, and every cell that
// stays travels to its place in the row while the headline counts it. At most 2.4 seconds.

const SPREAD = 260; // ms over which the candidates appear, from the middle outwards
const APPEAR = 140;
const LET_GO = 460; // when the rejected candidates start to fade
const FIRST_DEPARTURE = 520;
const TRAVEL = 560;
const LAST_ARRIVAL = 2360;
const LONGEST_STEP = 85;
const TRAVEL_EASING = "cubic-bezier(0.45, 0, 0.12, 1)";

export const calm = matchMedia("(prefers-reduced-motion: reduce)");

export class Count {
  #animations = [];
  #tidy = [];

  /**
   * `cells` are the counted cells of the chosen method in the order of its row, `others` those
   * of the other method. `onArrival(cell)` runs as each cell reaches its slot.
   */
  constructor({ photo, rows, cells, others, rejected, onArrival }) {
    const longest = Math.max(cells.length, others.length);
    const room = LAST_ARRIVAL - TRAVEL - FIRST_DEPARTURE;
    const step = Math.min(LONGEST_STEP, room / Math.max(1, longest - 1));
    const departure = (i) => FIRST_DEPARTURE + i * step;

    const { width, height } = photo.size;
    const appearance = ({ box }) => {
      const x = (box[0] + box[2]) / 2 - width / 2;
      const y = (box[1] + box[3]) / 2 - height / 2;
      return SPREAD * (Math.hypot(x, y) / Math.hypot(width / 2, height / 2));
    };

    const lines = photo.drawCandidates([...cells, ...rejected].map((cell) => cell.path));
    this.#tidy.push(() => lines.forEach((line) => line.remove()));
    [...cells, ...rejected].forEach((cell, i) => {
      const from = appearance(cell);
      const until = i < cells.length ? departure(i) : LET_GO;
      const total = until + 200 - from;
      this.#play(lines[i], from, total, {
        opacity: [0, 1, 1, 0],
        offset: [0, APPEAR / total, 1 - 200 / total, 1],
      });
    });

    // Measure everything before anything moves, so that the browser lays the page out once.
    const cutouts = cells.map((cell) => rows.buttons.get(cell).firstChild);
    const slots = cutouts.map((cutout) => cutout.getBoundingClientRect());
    const starts = cells.map((cell) => photo.onScreen(cell.box));
    cells.forEach((cell, i) => {
      this.#play(photo.outlines.get(cell), departure(i), 180, { opacity: [0, 1] });
      const [cutout, slot, start] = [cutouts[i], slots[i], starts[i]];
      const move = `translate(${start.left - slot.left}px, ${start.top - slot.top}px)`;
      const flight = this.#play(cutout, departure(i), TRAVEL, {
        transform: [`${move} scale(${start.width / slot.width})`, "none"],
        easing: TRAVEL_EASING,
      });
      // Hidden until it leaves; a cell must not cover the photo before its turn.
      this.#play(cutout, 0, departure(i), { visibility: ["hidden", "hidden"] });
      flight.finished.then(() => onArrival(cell), () => {});
    });
    others.forEach((cell, i) => {
      const arrival = this.#play(rows.buttons.get(cell), departure(i) + TRAVEL - 200, 200, { opacity: [0, 1] });
      arrival.finished.then(() => onArrival(cell), () => {});
    });

    this.finished = Promise.allSettled(this.#animations.map((a) => a.finished)).then(() => {
      this.#tidy.forEach((undo) => undo());
    });
  }

  /** The page underneath is already in its final state, so ending early is always safe. */
  #play(element, delay, duration, frames) {
    const animation = element.animate(frames, { delay, duration, fill: "backwards" });
    this.#animations.push(animation);
    return animation;
  }

  finish() {
    this.#animations.forEach((animation) => animation.finish());
  }
}
