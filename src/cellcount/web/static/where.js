// The mark that says where on the long page the visitor is, and takes them elsewhere.

import { calm, html } from "./pinned.js";
import { say } from "./text.js";

/** `places` are {key, element, go?}; `go` overrides scrolling to the element. */
export class Where {
  #at = -1;

  constructor(places) {
    this.places = places;
    this.buttons = places.map((place, i) => {
      const button = html("button", "", html("span"));
      button.type = "button";
      button.addEventListener("click", () => this.#go(i));
      return button;
    });
    this.name = html("p");
    this.name.ariaHidden = "true";
    this.node = html(
      "nav",
      "where",
      this.name,
      html("ol", "", ...this.buttons.map((b) => html("li", "", b))),
    );
    document.body.append(this.node);
  }

  #go(i) {
    const { element, go } = this.places[i];
    if (go) go();
    else element.scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" });
  }

  write() {
    this.node.ariaLabel = say("sections");
    this.buttons.forEach((button, i) => {
      button.ariaLabel = say(this.places[i].key);
      button.firstChild.textContent = say(this.places[i].key);
    });
    this.#label();
  }

  #label() {
    const place = this.places[this.#at];
    if (place) this.name.textContent = `${this.#at + 1}/${this.places.length} · ${say(place.key)}`;
  }

  update() {
    // The last place whose top has passed the upper third of the window.
    let at = 0;
    this.places.forEach(({ element, passed }, i) => {
      const gone = passed ? passed() : element.getBoundingClientRect().top < innerHeight * 0.4;
      if (gone) at = i;
    });
    this.node.classList.toggle("away", at === 0);
    if (at === this.#at) return;
    this.#at = at;
    this.buttons.forEach((b, i) => (b.ariaCurrent = i === at ? "true" : null));
    this.#label();
  }
}
