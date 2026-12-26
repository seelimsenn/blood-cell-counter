"""Write the pictures and numbers behind the "how it works" part of the web page.

Everything the page shows there comes out of the methods' own code: the stain maps, the votes,
every candidate and what became of it. `uv run cellcount explain` writes them after `download`
and `train`. The result is committed, so the page needs neither the dataset nor the time.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from sklearn.metrics import balanced_accuracy_score

from cellcount import baseline, improved
from cellcount.candidates import DIRECTIONS, WORKING_RADIUS, edge_points, vote_surface
from cellcount.dataset import Labels, load_image, load_labels, parse_annotation, split_ids
from cellcount.metrics import match
from cellcount.paths import RESULTS, SAMPLES
from cellcount.scale import BCCD_CELL_RADIUS
from cellcount.train import lessons
from cellcount.types import CountResult, Detection

STORY = Path(__file__).parent / "web" / "static" / "story"

# Colours of the page (blue, green, red): the dark ground, the light ink, the stain blue.
GROUND = (25, 15, 20)
INK = (239, 241, 241)
ACCENT = (255, 128, 120)
WHITE = (255, 255, 255)

EDGE_DASHES = 420
"""How many of the voting edge pixels the page draws."""
WORKERS = 4


def steps(image: np.ndarray, cell_radius: float) -> tuple[dict, dict[str, np.ndarray]]:
    """What the improved method does to one photo: numbers, and pictures of its maps."""
    height, width = image.shape[:2]
    stain = improved.working_stain(image, cell_radius)
    enlarge = np.array([width / stain.dye.shape[1], height / stain.dye.shape[0]])

    margin = WORKING_RADIUS
    votes = vote_surface(stain.dye)[margin:-margin, margin:-margin]

    examined = improved.examine(image, cell_radius)
    kinds, scores = improved.judge(examined)
    best = set(improved.best_without_overlap(examined.boxes, scores))

    def fate(i: int) -> str:
        if i not in best:
            return "copy"  # a better candidate lies in the same place
        return "kept" if scores[i] >= improved.MIN_SCORE else "doubt"

    # Every second corner is plenty for thin lines, and halves the file.
    candidates = [
        [_round(examined.outlines[i][::2]), str(kinds[i]), round(float(scores[i]), 2), fate(i)]
        for i in range(len(scores))
    ]
    data = {
        "width": width,
        "height": height,
        "edges": _edges(stain.dye, enlarge),
        "candidates": candidates,
        "star": _star(examined, kinds, scores, best, width, height),
    }
    pictures = {
        "dye": _paint(stain.dye / 1.5, INK),
        # on white, so that the page can lay it over the other map and only purple tints it
        "purple": _paint(stain.purple / 0.8, ACCENT, ground=WHITE),
        "votes": _paint((votes / np.percentile(votes, 99.5)) ** 1.4, INK),
    }
    return data, pictures


def _round(points: np.ndarray) -> list:
    return np.rint(points).astype(int).tolist()


def _paint(
    values: np.ndarray, colour: tuple[int, int, int], ground: tuple[int, int, int] = GROUND
) -> np.ndarray:
    """A map as a picture: `ground` where it is 0, `colour` where it is 1."""
    share = np.clip(values, 0, 1)[..., None]
    return (np.array(ground) * (1 - share) + np.array(colour) * share).astype(np.uint8)


def _edges(dye: np.ndarray, enlarge: np.ndarray) -> list:
    """Some of the edge pixels as they vote: from where, and to which point."""
    x, y, inward_x, inward_y, strength = edge_points(dye, faintest=0.045)
    strong = np.argsort(-strength, kind="stable")[: len(strength) // 2]
    chosen = np.random.default_rng(0).choice(strong, min(EDGE_DASHES, len(strong)), replace=False)
    start = np.stack([x[chosen], y[chosen]], axis=1)
    towards = np.stack([inward_x[chosen], inward_y[chosen]], axis=1)
    end = start + WORKING_RADIUS * towards
    return _round(np.concatenate([(start + 0.5) * enlarge, (end + 0.5) * enlarge], axis=1))


def _star(examined, kinds, scores, best, width: int, height: int) -> dict:
    """One found red cell to show the tracing on: whole, and if possible with a neighbour."""

    def whole(i: int) -> bool:
        x1, y1, x2, y2 = examined.boxes[i]
        return x1 > 8 and y1 > 8 and x2 < width - 8 and y2 < height - 8

    found = [i for i in best if scores[i] >= improved.MIN_SCORE and kinds[i] == "rbc"]
    inner = [i for i in found if whole(i)] or found
    if not inner:
        return {"points": [], "centre": [width / 2, height / 2]}
    overlaps = improved.box_overlaps(examined.boxes[inner], examined.boxes[found])
    neighbours = (overlaps > 0.02).sum(axis=1) - 1  # the cell itself is in both lists
    chosen = inner[int(np.lexsort((scores[inner], neighbours > 0))[-1])]
    points = examined.outlines[chosen]
    assert len(points) == DIRECTIONS
    return {"points": _round(points), "centre": _round(points.mean(axis=0))}


# --- the data ---


def facts() -> dict:
    """Numbers about the dataset, read from the files the earlier steps wrote."""
    audit = json.loads((RESULTS / "label_audit.json").read_text())
    return {
        "images": audit["images"],
        "split": {part: len(split_ids(part)) for part in ("train", "val", "test")},
        "without_red_labels": len(audit["cells_visible_but_no_rbc_label"]),
        "median_coverage": {p: audit["coverage"][p]["median"] for p in ("train", "val", "test")},
    }


# --- what the classifier relies on ---


def family(feature: str) -> str:
    """Which part of a candidate a feature looks at."""
    if feature.startswith("purple"):
        return "purple"
    if feature.startswith("edge"):
        return "edge"
    if feature.startswith("background"):
        return "around"
    if feature.startswith("dye"):
        depth = float(feature.rsplit("_", 1)[1])
        return "centre" if depth <= 0.4 else "rim" if depth <= 1 else "around"
    if feature == "votes":
        return "votes"
    return (
        "size" if feature in ("radius", "visible_width", "visible_height", "outside") else "shape"
    )


def importance(rounds: int = 5) -> dict:
    """How much worse the classifier sorts candidates when one family of features is shuffled.

    Features of a family say nearly the same thing, so shuffling one alone would show little.
    Measured on the candidates of the validation photos whose answer can be trusted.
    """
    names = split_ids("val")
    with ProcessPoolExecutor(WORKERS) as pool:
        parts = list(pool.map(lessons, names, chunksize=4))
    table = np.concatenate([part for part, _ in parts])
    kinds = np.concatenate([part for _, part in parts])
    features = list(improved.examine(load_image(names[0]), BCCD_CELL_RADIUS).features)
    model = improved.load_model()

    def quality(rows: np.ndarray) -> float:
        return float(balanced_accuracy_score(kinds, model.predict(rows)))

    whole = quality(table)
    random = np.random.default_rng(0)
    drop = {}
    for name in dict.fromkeys(map(family, features)):
        columns = [i for i, feature in enumerate(features) if family(feature) == name]
        scores = []
        for _ in range(rounds):
            shuffled = table.copy()
            shuffled[:, columns] = table[random.permutation(len(table))][:, columns]
            scores.append(quality(shuffled))
        drop[name] = round(whole - float(np.mean(scores)), 4)
    return {
        "part": "val",
        "candidates": len(kinds),
        "measure": "balanced accuracy",
        "with_everything": round(whole, 4),
        "drop_when_shuffled": dict(sorted(drop.items(), key=lambda item: -item[1])),
    }


# --- the sample photos ---


def read_sample(name: str) -> tuple[np.ndarray, Labels]:
    """One of the photos the app ships with; they lie in one folder, unlike the dataset."""
    image = cv2.imread(str(SAMPLES / f"{name}.jpg"), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SAMPLES / f"{name}.jpg")
    return image, parse_annotation((SAMPLES / f"{name}.xml").read_text())


def _outlines(found: CountResult) -> list:
    return [_detection(d) for d in found.detections]


def _detection(d: Detection) -> dict:
    points = np.array(d.outline)[:: 2 if len(d.outline) > 24 else 1]
    return {"kind": d.kind, "box": [round(v) for v in d.box], "outline": _round(points)}


def examples(names: list[str]) -> list[dict]:
    """Both methods on the sample photos the app ships with."""
    out = []
    for name in names:
        image, labels = read_sample(name)
        height, width = image.shape[:2]
        new = improved.count_cells(image.copy(), BCCD_CELL_RADIUS)
        missed, extra = mistakes(labels, new)
        out.append(
            {
                "id": name,
                "width": width,
                "height": height,
                "labels": {"rbc": len(labels.rbc), "wbc": len(labels.wbc)},
                "baseline": _outlines(baseline.count_cells(image.copy(), BCCD_CELL_RADIUS)),
                "improved": _outlines(new),
                # red cells only: labels nothing matched, and found outlines no label matches
                "missed": [list(box) for box in missed],
                "extra": [new.detections.index(d) for d in extra],
            }
        )
    return out


# --- the test photos: where counting goes wrong ---


def _both(name: str) -> tuple[str, Labels, CountResult, CountResult]:
    cv2.setNumThreads(1)
    image, labels = load_image(name), load_labels(name)
    old = baseline.count_cells(image.copy(), BCCD_CELL_RADIUS)
    return name, labels, old, improved.count_cells(image, BCCD_CELL_RADIUS)


def mistakes(labels: Labels, found: CountResult) -> tuple[list, list]:
    """Red cell labels that nothing matched, and red cells found where no label is."""
    red = [d for d in found.detections if d.kind == "rbc"]
    pairs = match(red, labels.rbc)
    matched_boxes = {box for _, box in pairs}
    matched_cells = {cell for cell, _ in pairs}
    missed = [box for i, box in enumerate(labels.rbc) if i not in matched_boxes]
    extra = [d for i, d in enumerate(red) if i not in matched_cells]
    return missed, extra


def counts(runs: list) -> list[list[int]]:
    """Per photo: red cells labelled, counted by the old and by the new method."""

    def red(found: CountResult) -> int:
        return found.count("rbc")

    return [[len(labels.rbc), red(old), red(new)] for _, labels, old, new in runs]


def test_runs() -> list:
    with ProcessPoolExecutor(WORKERS) as pool:
        return list(pool.map(_both, split_ids("test")))


def write_story(out: Path = STORY) -> None:
    out.mkdir(parents=True, exist_ok=True)
    names = sorted(p.stem for p in SAMPLES.glob("*.jpg"))
    shown = names[0]
    data, pictures = steps(read_sample(shown)[0], BCCD_CELL_RADIUS)
    for name, picture in pictures.items():
        cv2.imwrite(str(out / f"{name}.jpg"), picture, [cv2.IMWRITE_JPEG_QUALITY, 82])

    weights = importance()
    (RESULTS / "importance.json").write_text(json.dumps(weights, indent=2) + "\n")
    runs = test_runs()
    story = {
        "steps": {"id": shown, **data},
        "examples": examples(names),
        "counts": counts(runs),
        "importance": weights["drop_when_shuffled"],
        "model_score": weights["with_everything"],
        "data": facts(),
    }
    (out / "story.json").write_text(json.dumps(story, separators=(",", ":")) + "\n")
    fates = [fate for *_, fate in data["candidates"]]
    print(f"{len(fates)} candidates on {shown}, {fates.count('kept')} kept")
    print(f"written to {out}; most relied on: {', '.join(list(weights['drop_when_shuffled'])[:4])}")
