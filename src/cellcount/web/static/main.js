// Holds what the page is showing and connects the parts to each other.

import { Problem, analyze, checkFile, fetchResults, fetchSamples, sampleUrl } from "./api.js";
import { arrange, curve } from "./cells.js";
import { Count, calm } from "./count.js";
import { Photo } from "./photo.js";
import { drawResults } from "./results.js";
import { Rows } from "./rows.js";
import { chooseLanguage, language, say } from "./text.js";

const SIZE_PAUSE = 300; // ms the size slider has to rest before the photo is counted again

const $ = (id) => document.getElementById(id);
const page = document.querySelector("main");
const photo = new Photo($("stage"));
const rows = new Rows($("rows"), point);

const state = {
  samples: [],
  results: undefined, // the measured results, or null once the server said there are none
  method: "improved", // or "baseline" or "compare"
  current: null, // {id, place} for a sample, {file, url, place} for an upload
  answer: null, // what the server said about the current photo
  cells: null, // the same, arranged for drawing
  problem: null, // error code
};
let count = null; // the running count, if any
let request = null; // the running request, so that a newer one can replace it
let sizeTimer; // the count that waits for the size slider to come to rest

// "no white cells" reads better than "0 white cells", except while the numbers are still running.
const reds = (n) => (n === 0 && !count ? say("noRed") : say("red", n));
const whites = (n) => (n === 0 && !count ? say("noWhite") : say("white", n));

// --- Text ----------------------------------------------------------------------------------

function part(className, text) {
  const span = document.createElement("span");
  span.className = className;
  span.textContent = text;
  return span;
}

/** "18 alyuvar, 1 akyuvar" with the white cells in their own colour. */
function tally({ rbc, wbc }) {
  return [part("red", `${reds(rbc)},`), " ", part("white", whites(wbc))];
}

function writeHeadline(counts) {
  const headline = $("headline");
  headline.classList.toggle("both", state.method === "compare" && Boolean(counts));
  if (!counts) {
    headline.textContent = say(state.problem ? "failed" : "searching");
  } else if (state.method === "compare") {
    headline.replaceChildren(
      ...["improved", "baseline"].map((method) => {
        const line = part("line", `${say(method === "baseline" ? "oldShort" : "newShort")}: `);
        line.append(...tally(counts[method]));
        return line;
      }),
    );
  } else if (counts[state.method].rbc + counts[state.method].wbc === 0 && !count) {
    headline.textContent = say("nothing");
  } else {
    headline.replaceChildren(...tally(counts[state.method]));
  }
  for (const method of ["improved", "baseline"]) {
    rows.setTotal(method, counts ? `${say("red", counts[method].rbc)}, ${say("white", counts[method].wbc)}` : "");
  }
}

function finalCounts() {
  if (!state.answer) return null;
  const { improved, baseline } = state.answer.methods;
  return { improved: improved.counts, baseline: baseline.counts };
}

function explanation() {
  if (!state.answer) return "";
  const { labels, cell_radius_source: source } = state.answer;
  const { improved, baseline } = state.cells;
  const alone = (cells) => [...cells.rbc, ...cells.wbc].filter((cell) => !cell.partner).length;
  let more = "";
  if (labels) more = say("labels", reds(labels.rbc), whites(labels.wbc));
  else if (source === "estimated") more = say("sizeHelp");
  if (state.method === "compare") {
    return `${say("aboutCompare")} ${say("onlyIn", alone(improved), alone(baseline))}`;
  }
  const { rbc, wbc } = finalCounts()[state.method];
  if (rbc + wbc === 0) return say("nothingHelp");
  return `${say(state.method === "improved" ? "aboutImproved" : "aboutBaseline")} ${more}`;
}

/** Write every text again. Called whenever the language or the state changes. */
function write() {
  document.documentElement.lang = language;
  document.title = say("title");
  for (const element of document.querySelectorAll("[data-text]")) {
    element.textContent = say(element.dataset.text);
  }
  for (const element of document.querySelectorAll("[data-label]")) {
    element.ariaLabel = say(element.dataset.label);
  }
  for (const button of document.querySelectorAll(".languages button")) {
    button.ariaPressed = button.value === language;
  }
  [...$("samples").querySelectorAll("button")].forEach((button, i) => {
    button.ariaLabel = say("sample", i + 1);
  });
  if (photo.image) photo.image.alt = say("photo");
  if (!count) writeHeadline(finalCounts());
  $("explanation").textContent = explanation();
  rows.translate(state.method === "compare");
  writeSize();
  $("size").hidden = !(state.answer && state.current.file);
  $("problem").hidden = !state.problem;
  $("problem-text").textContent = state.problem ? say(state.problem) : "";
  $("retry").hidden = !["offline", "unexpected"].includes(state.problem);
  drawResults($("results"), state.results);
}

// --- Showing a photo -----------------------------------------------------------------------

function finishCount() {
  count?.finish();
}

function markSample() {
  const { place, file } = state.current;
  $("samples").style.setProperty("--place", place);
  $("samples").classList.toggle("none", Boolean(file));
  [...$("samples").querySelectorAll("button")].forEach((button, i) => {
    button.ariaCurrent = i === place && !file ? "true" : null;
  });
}

/** Slide a photo in, have it counted, and play the count. */
async function open(next) {
  clearTimeout(sizeTimer);
  finishCount();
  point(null);
  const previous = state.current;
  const moves = previous && previous.url !== next.url && !calm.matches;
  const direction = moves ? Math.sign(next.place - previous.place) || 1 : 0;
  if (previous?.file && previous !== next) URL.revokeObjectURL(previous.url);
  Object.assign(state, { current: next, answer: null, cells: null, problem: null });
  rows.build(rows.length, null); // same length, so that nothing jumps meanwhile
  markSample();
  write();
  const shown = photo.show(next.url, say("photo"), direction);
  await runAnalysis(null, shown);
}

async function runAnalysis(cellRadius, shown = Promise.resolve()) {
  request?.abort();
  const own = (request = new AbortController());
  page.setAttribute("aria-busy", "true");
  try {
    const [answer] = await Promise.all([analyze(state.current, cellRadius, own.signal), shown]);
    if (own.signal.aborted) return;
    receive(answer);
  } catch (error) {
    if (own.signal.aborted) return;
    fail(error);
  } finally {
    if (request === own) page.removeAttribute("aria-busy");
  }
}

function receive(answer) {
  state.answer = answer;
  state.problem = null;
  state.cells = arrange(answer.methods);
  document.documentElement.style.setProperty("--ground", answer.ground);
  page.dataset.size = answer.cell_radius_source;
  photo.draw(state.cells);
  rows.fill(state.cells, answer.labels, photo.image, answer.cell_radius);
  prepareSize();
  startCount();
  write();
  announce();
}

/** Tell screen readers the numbers of what is shown now. */
function announce() {
  const counts = finalCounts();
  if (!counts) return;
  const spoken = (method) => {
    const { rbc, wbc } = counts[method];
    return `${say(method)}: ${say("red", rbc)}, ${say("white", wbc)}`;
  };
  $("announcement").textContent =
    state.method === "compare"
      ? `${say("compare")}. ${spoken("improved")}. ${spoken("baseline")}.`
      : spoken(state.method);
}

function startCount() {
  if (calm.matches || document.hidden) return;
  const chosen = state.method === "baseline" ? "baseline" : "improved";
  const other = chosen === "improved" ? "baseline" : "improved";
  const all = ({ rbc, wbc }) => [...rbc, ...wbc];
  const soFar = { improved: { rbc: 0, wbc: 0 }, baseline: { rbc: 0, wbc: 0 } };
  const own = (count = new Count({
    photo,
    rows,
    cells: all(state.cells[chosen]),
    others: all(state.cells[other]),
    rejected: state.answer.methods[chosen].rejected.map((d) => ({ ...d, path: curve(d.outline) })),
    onArrival: (cell) => {
      if (count !== own) return;
      soFar[cell.method][cell.kind] += 1;
      writeHeadline(soFar);
    },
  }));
  writeHeadline(soFar);
  own.finished.then(() => {
    if (count !== own) return;
    count = null;
    writeHeadline(finalCounts());
  });
}

function fail(error) {
  if (!(error instanceof Problem)) console.error(error);
  // Codes without a sentence of their own can only come from a mistake in this page.
  state.problem = error instanceof Problem && say(error.code) ? error.code : "unexpected";
  write();
}

// --- Pointing at a cell --------------------------------------------------------------------

function point(cell) {
  if (count) return;
  rows.lift(cell);
  photo.light(cell);
}

$("stage").addEventListener("pointerover", (event) => {
  if (count || state.method === "compare") return;
  rows.lift(event.target.closest(".outline")?.cell ?? null);
});
$("stage").addEventListener("pointerleave", (event) => {
  if (event.pointerType === "mouse") rows.lift(null);
});
$("stage").addEventListener("pointerdown", () => {
  finishCount();
  photo.light(null);
});

// --- Method and comparison -----------------------------------------------------------------

for (const radio of document.querySelectorAll("[name=method]")) {
  radio.addEventListener("change", () => {
    finishCount();
    state.method = radio.value;
    page.dataset.method = radio.value;
    write();
    announce();
  });
}

function split(share) {
  $("split").value = share;
  $("stage").style.setProperty("--split", `${$("split").value}%`);
}

function dragSplit(event) {
  if (state.method !== "compare" || event.buttons !== 1) return;
  const { left, width } = $("stage").getBoundingClientRect();
  $("stage").classList.add("dragging");
  split((100 * (event.clientX - left)) / width);
}
$("stage").addEventListener("pointerdown", dragSplit);
$("stage").addEventListener("pointermove", dragSplit);
for (const type of ["pointerup", "pointercancel", "pointerleave"]) {
  $("stage").addEventListener(type, () => $("stage").classList.remove("dragging"));
}
$("split").addEventListener("input", (event) => split(event.target.value));

// --- Own photos ----------------------------------------------------------------------------

async function openFile(file) {
  if (!file) return;
  try {
    checkFile(file);
    const url = URL.createObjectURL(file);
    await Object.assign(new Image(), { src: url }).decode().catch(() => {
      throw new Problem("not_an_image");
    });
    await open({ file, url, place: state.samples.length });
  } catch (error) {
    fail(error);
  }
}

$("upload").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", (event) => {
  openFile(event.target.files[0]);
  event.target.value = ""; // so that choosing the same file again counts as a change
});

// A photo dropped beside the target must not make the browser leave the page.
window.addEventListener("dragover", (event) => event.preventDefault());
window.addEventListener("drop", (event) => event.preventDefault());
$("stage").addEventListener("dragover", () => $("stage").classList.add("dropping"));
$("stage").addEventListener("dragleave", () => $("stage").classList.remove("dropping"));
$("stage").addEventListener("drop", (event) => {
  $("stage").classList.remove("dropping");
  openFile(event.dataTransfer.files[0]);
});

function prepareSize() {
  const { width, height, cell_radius: radius } = state.answer;
  const longest = Math.max(width, height); // the server accepts no larger radius
  const step = Math.max(1, Math.round(longest / 640));
  const max = Math.min(longest, Math.max(160 * step, radius));
  Object.assign($("radius"), { min: 4 * step, max, step, value: radius });
  showSize();
}

function writeSize() {
  const text = say("sizeValue", Math.round(2 * $("radius").value));
  $("radius-value").textContent = text;
  $("radius").ariaValueText = text;
}

function showSize() {
  photo.showSize(Number($("radius").value), state.cells.improved.rbc);
  writeSize();
}

$("radius").addEventListener("input", showSize);
$("radius").addEventListener("change", () => {
  const radius = Number($("radius").value);
  clearTimeout(sizeTimer);
  request?.abort(); // its answer would move the slider back
  sizeTimer = setTimeout(() => runAnalysis(radius), SIZE_PAUSE);
});

// --- Start ---------------------------------------------------------------------------------

for (const button of document.querySelectorAll(".languages button")) {
  button.addEventListener("click", () => {
    chooseLanguage(button.value);
    write();
  });
}

async function showResults() {
  try {
    state.results = await fetchResults();
  } catch (error) {
    if (error.code === "no_results") state.results = null;
  }
  drawResults($("results"), state.results);
}

async function start() {
  state.problem = null;
  write();
  try {
    state.samples = await fetchSamples();
  } catch (error) {
    return fail(error);
  }
  $("samples").replaceChildren(
    ...state.samples.map(({ id }, place) => {
      const button = document.createElement("button");
      button.type = "button";
      button.append(Object.assign(new Image(), { src: sampleUrl(id), alt: "" }));
      button.addEventListener("click", () => open({ id, url: sampleUrl(id), place }));
      return button;
    }),
  );
  showResults();
  const [first] = state.samples;
  if (first) await open({ id: first.id, url: sampleUrl(first.id), place: 0 });
}

$("retry").addEventListener("click", () => (state.current ? open(state.current) : start()));

start();
