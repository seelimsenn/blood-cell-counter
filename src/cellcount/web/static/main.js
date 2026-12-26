// Holds what the page is showing and connects the parts to each other.

import { Problem, analyze, checkFile, fetchResults, fetchSamples, sampleUrl } from "./api.js";
import { Morph } from "./morph.js";
import { drawResults } from "./results.js";
import { counted, tracksOf } from "./shapes.js";
import { Stage } from "./stage.js";
import { buildStory } from "./story.js";
import { chooseLanguage, language, say } from "./text.js";

const SIZE_PAUSE = 300; // ms the size slider has to rest before the photo is counted again
const OPENED_AT = 0.6; // share of the scroll after which the photo is fully open
const DEMO_PAUSE = 1500; // ms the old method's circles stay before turning into the new outlines

const $ = (id) => document.getElementById(id);
const root = document.documentElement;
const stage = new Stage($("frame"));

// Without movement, or on a screen too low to pin anything, the page is one still column.
const flat = matchMedia("(prefers-reduced-motion: reduce), (max-height: 33rem)");
const calm = matchMedia("(prefers-reduced-motion: reduce)");

const state = {
  samples: [],
  results: undefined, // the measured results, or null once the server said there are none
  method: "improved", // or "baseline"
  current: null, // {id, place} for a sample, {file, url, place} for an upload
  answer: null, // what the server said about the current photo
  tracks: [],
  shown: null, // how many cells are on screen right now
  problem: null, // error code of the photo on show
  notice: null, // error code of a file that was turned away; the photo on show is still fine
};
let morph = null;
let story = null; // the longer part of the page, once it is built
let request = null; // the running request, so that a newer one can replace it
let sizeTimer;
let demo = "waiting"; // then a timer while it runs, then "over"

const side = () => (state.method === "improved" ? 1 : 0);
const finalCount = () => counted(state.tracks, side);
const sentence = ({ rbc, wbc }) =>
  `${say("red", rbc)}, ${wbc ? say("white", wbc) : say("noWhite")}`;

// --- Text ----------------------------------------------------------------------------------

function writeNumbers(count) {
  state.shown = count;
  const known = state.answer !== null;
  $("red").textContent = known ? count.rbc : "–";
  $("white").textContent = known ? count.wbc : "–";
  $("red-word").textContent = say("redWord", count.rbc);
  $("white-word").textContent = say("whiteWord", count.wbc);
}

function about() {
  if (!state.answer) return say(state.problem ? "failed" : "searching");
  const { rbc, wbc } = finalCount();
  if (rbc + wbc === 0) return say("nothingHelp");
  return say(state.method === "improved" ? "newSays" : "oldSays");
}

/** Write every text again. Called whenever the language or the state changes. */
function write() {
  root.lang = language;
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
  [...$("samples").children].forEach((button, i) => {
    button.ariaLabel = say("sample", i + 1);
    button.ariaCurrent = !state.current?.file && state.current?.place === i ? "true" : null;
  });
  if (stage.image) stage.image.alt = state.answer ? `${say("photo")}: ${sentence(finalCount())}` : say("photo");
  writeNumbers(state.shown ?? { rbc: 0, wbc: 0 });
  $("about").textContent = about();
  // A whole paragraph of advice does not fit in the size of the headline sentence.
  $("about").classList.toggle("long", state.answer !== null && finalCount().rbc + finalCount().wbc === 0);
  writeSize();
  $("size").hidden = !(state.answer && state.current.file);
  const trouble = state.problem ?? state.notice;
  $("pane").classList.toggle("failed", state.problem !== null);
  $("problem").hidden = !trouble;
  $("problem-text").textContent = trouble ? say(trouble) : "";
  $("retry").hidden = !["offline", "unexpected"].includes(state.problem);
  drawResults($("results"), state.results);
  story?.write();
}

function announce() {
  if (state.answer) $("announcement").textContent = `${about()} ${sentence(finalCount())}.`;
}

// --- Showing a photo -----------------------------------------------------------------------

/** Fade a photo in, have it counted, and let its cells appear. */
async function open(next) {
  clearTimeout(sizeTimer);
  if (state.current?.file && state.current !== next) URL.revokeObjectURL(state.current.url);
  Object.assign(state, { current: next, answer: null, tracks: [], shown: null, problem: null, notice: null });
  morph?.stop();
  write();
  const shown = stage.show(next.url, say("photo"), !calm.matches);
  await runAnalysis(next.radius ?? null, shown);
}

async function runAnalysis(cellRadius, shown = Promise.resolve()) {
  request?.abort();
  const own = (request = new AbortController());
  $("pane").setAttribute("aria-busy", "true");
  try {
    const [answer] = await Promise.all([analyze(state.current, cellRadius, own.signal), shown]);
    if (own.signal.aborted) return;
    receive(answer);
  } catch (error) {
    if (own.signal.aborted) return;
    fail(error);
  } finally {
    if (request === own) $("pane").removeAttribute("aria-busy");
  }
}

function receive(answer) {
  state.answer = answer;
  state.problem = null;
  state.tracks = tracksOf(answer.methods);
  root.style.setProperty("--glass", answer.ground);
  morph?.stop();
  stage.layer.replaceChildren();
  morph = new Morph(stage.layer, state.tracks, answer.width, answer.height, writeNumbers);
  morph.turn(side(), false);
  morph.reveal(!calm.matches && !document.hidden);
  prepareSize();
  write();
  announce();
}

// Codes without a sentence of their own can only come from a mistake in this page.
function codeOf(error) {
  if (!(error instanceof Problem)) console.error(error);
  return error instanceof Problem && say(error.code) ? error.code : "unexpected";
}

function fail(error) {
  state.problem = codeOf(error);
  write();
}

// --- Old and new ---------------------------------------------------------------------------

function choose(method) {
  state.method = method;
  state.notice = null;
  document.querySelector(`[name=method][value=${method}]`).checked = true;
  morph?.turn(side(), !calm.matches);
  write();
  announce();
}

/** Returns whether the demonstration was in the middle of showing the old method. */
function endDemo() {
  const running = typeof demo === "number";
  if (running) clearTimeout(demo);
  demo = "over";
  return running;
}

/** The visitor turned to something else: do not leave them on the side they never chose. */
function interruptDemo() {
  if (endDemo()) choose("improved");
}

/** Once, when the photo has opened: show the circles, then let them turn into the real edges. */
function playDemo() {
  if (demo !== "waiting" || !state.answer || flat.matches) return;
  choose("baseline");
  demo = setTimeout(() => {
    endDemo();
    choose("improved");
  }, DEMO_PAUSE + 1500);
}

for (const radio of document.querySelectorAll("[name=method]")) {
  // A click also counts when it lands on the side the demonstration has just chosen.
  radio.addEventListener("click", endDemo);
  radio.addEventListener("change", () => choose(radio.value));
}

// --- Scrolling opens the view --------------------------------------------------------------

function scrolled() {
  const still = flat.matches;
  root.classList.toggle("flat", still);
  const { top, height } = $("scroller").getBoundingClientRect();
  const room = height - $("pane").offsetHeight;
  const progress = still || room <= 0 ? 1 : Math.min(1, Math.max(0, -top / room / OPENED_AT));
  stage.lens(still ? 1 : progress < 0.5 ? 4 * progress ** 3 : 1 - (-2 * progress + 2) ** 3 / 2);
  const closing = progress <= 0.5 && $("pane").classList.contains("open");
  $("pane").classList.toggle("open", progress > 0.5);
  // The controls vanish; the keyboard must not stay on one of them.
  if (closing && $("kit").contains(document.activeElement)) $("down").focus({ preventScroll: true });
  if (progress > 0.95) playDemo();
}

/** Scroll to where the photo is fully open and the switch is in reach. */
function openView() {
  if (flat.matches) return;
  const { top, height } = $("scroller").getBoundingClientRect();
  const room = height - $("pane").offsetHeight;
  scrollTo({ top: scrollY + top + room * 0.75, behavior: "smooth" });
}

addEventListener("scroll", scrolled, { passive: true });
addEventListener("resize", scrolled);
flat.addEventListener("change", scrolled);
$("down").addEventListener("click", (event) => {
  openView();
  // Pressed by keyboard: the button is about to vanish, so go on to the switch.
  if (event.detail === 0) document.querySelector("[name=method]:checked").focus({ preventScroll: true });
});
// The controls are invisible in the round view; a keyboard that reaches one opens the view.
$("kit").addEventListener("focusin", () => {
  if (!$("pane").classList.contains("open")) openView();
});

// --- Own photos ----------------------------------------------------------------------------

async function openFile(file) {
  if (!file) return;
  interruptDemo();
  try {
    checkFile(file);
    const url = URL.createObjectURL(file);
    await Object.assign(new Image(), { src: url }).decode().catch(() => {
      throw new Problem("not_an_image");
    });
    await open({ file, url, place: state.samples.length });
  } catch (error) {
    state.notice = codeOf(error);
    write();
  }
}

$("upload").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", (event) => {
  showPane();
  openFile(event.target.files[0]);
  event.target.value = ""; // so that choosing the same file again counts as a change
});

function openSample(place) {
  const { id } = state.samples[place] ?? {};
  if (!id) return;
  interruptDemo();
  showPane();
  open({ id, url: sampleUrl(id), place });
}

/** Bring the large photo back into view, from wherever on the page it was asked for. */
function showPane() {
  const { bottom } = $("scroller").getBoundingClientRect();
  if (bottom > innerHeight * 0.5) return;
  if (flat.matches) $("pane").scrollIntoView();
  else openView();
}

// A photo dropped beside the target must not make the browser leave the page.
addEventListener("dragover", (event) => event.preventDefault());
addEventListener("drop", (event) => event.preventDefault());
$("stage").addEventListener("dragover", () => $("stage").classList.add("dropping"));
$("stage").addEventListener("dragleave", () => $("stage").classList.remove("dropping"));
$("stage").addEventListener("drop", (event) => {
  $("stage").classList.remove("dropping");
  openFile(event.dataTransfer.files[0]);
});

// --- Size of a red cell, for uploads -------------------------------------------------------

function prepareSize() {
  const { width, height, cell_radius: radius } = state.answer;
  const longest = Math.max(width, height); // the server accepts no larger radius
  const step = Math.max(1, Math.round(longest / 640));
  const max = Math.min(longest, Math.max(160 * step, radius));
  Object.assign($("radius"), { min: 4 * step, max, step });
  // A size the visitor chose is already on the slider, or they have moved on from it since.
  if (state.answer.cell_radius_source !== "manual") $("radius").value = radius;
}

function writeSize() {
  const text = say("sizeValue", Math.round(2 * $("radius").value));
  $("radius-value").textContent = text;
  $("radius").ariaValueText = text;
}

$("radius").addEventListener("input", () => {
  writeSize();
  stage.showSize(Number($("radius").value), state.tracks);
});
$("radius").addEventListener("blur", () => stage.showSize(null));
$("radius").addEventListener("change", () => {
  const radius = Number($("radius").value);
  state.current.radius = radius; // so that "try again" keeps it
  clearTimeout(sizeTimer);
  request?.abort(); // its count is for a size that is no longer wanted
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
  scrolled();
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
      button.addEventListener("click", () => openSample(place));
      return button;
    }),
  );
  showResults();
  buildStory({
    openView: () => (flat.matches ? $("pane").scrollIntoView() : openView()),
    openSample,
    pick: () => $("file").click(),
    drop: (file) => {
      showPane();
      openFile(file);
    },
  }).then((built) => (story = built), console.error);
  const [first] = state.samples;
  if (first) await open({ id: first.id, url: sampleUrl(first.id), place: 0 });
  scrolled();
}

$("retry").addEventListener("click", () => (state.current ? open(state.current) : start()));

start();
