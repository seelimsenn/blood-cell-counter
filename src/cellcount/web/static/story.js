// Builds the longer story under the comparison and keeps it in step with scrolling and language.

import { Pinned, calm, flat } from "./pinned.js";
import { circleScene, cellsScene, featuresScene, howScene } from "./scenes.js";
import { dataSection, examplesSection, mistakesSection, trySection } from "./sections.js";
import { Where } from "./where.js";

const $ = (id) => document.getElementById(id);

/**
 * `page` is what main.js offers: {openView(), openSample(place), pick(), drop(file)}.
 * The rest of the page works without the story, so a missing story.json only leaves it shorter.
 */
export async function buildStory(page) {
  const response = await fetch("story/story.json");
  if (!response.ok) throw new Error(`story.json: ${response.status}`);
  const story = await response.json();

  const pinned = [
    ["cells", cellsScene],
    ["circle", circleScene],
    ["how", howScene],
    ["features", featuresScene],
  ].map(([id, scene]) => new Pinned($(id), scene(story)));
  pinned.forEach((p) => p.mount());
  const plain = [
    examplesSection($("examples"), story, { open: page.openSample }),
    mistakesSection($("mistakes"), story),
    trySection($("try"), page),
    dataSection($("data"), story),
  ];

  const scroller = $("scroller");
  const passed = (share) => () => {
    const { top, height } = scroller.getBoundingClientRect();
    const room = height - $("pane").offsetHeight;
    return room > 0 && -top > room * share;
  };
  const where = new Where([
    { key: "sceneStart", element: scroller, go: () => scrollTo({ top: 0, behavior: calm.matches ? "auto" : "smooth" }) },
    { key: "sceneCompare", element: scroller, passed: passed(0.3), go: page.openView },
    ...["cells", "circle", "how", "features", "examples", "results", "mistakes", "try", "data"].map(
      (id) => ({ key: `scene${id[0].toUpperCase()}${id.slice(1)}`, element: $(id) }),
    ),
  ]);

  const update = () => {
    pinned.forEach((p) => p.update());
    where.update();
  };
  const write = () => {
    pinned.forEach((p) => p.write());
    plain.forEach((p) => p.write());
    where.write();
  };
  addEventListener("scroll", update, { passive: true });
  addEventListener("resize", update);
  flat.addEventListener("change", () => {
    pinned.forEach((p) => p.mount());
    update();
  });
  write();
  update();
  return { write };
}
