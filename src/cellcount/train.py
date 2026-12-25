"""Teach the classifier which candidates are red cells, white cells or neither."""

from concurrent.futures import ProcessPoolExecutor

import cv2
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from cellcount.audit import WELL_LABELLED, label_coverage
from cellcount.dataset import Labels, load_image, load_labels, split_ids
from cellcount.improved import MODEL_FILE, box_overlaps, examine
from cellcount.scale import BCCD_CELL_RADIUS

SEED = 0
BACKGROUND = "background"

SAME_CELL = {"rbc": 0.7, "wbc": 0.5}
"""IoU with a label from which a candidate is a good example of that kind.

Stricter than the 0.5 of the evaluation for red cells, so that among several outlines of one
cell the best one scores highest."""
OTHER_PLACE = 0.45
"""A red cell outline between this and SAME_CELL["rbc"] is half right and teaches nothing."""
EXPLAINED = 0.6
MOSTLY_EMPTY = 0.7


def teach(
    boxes: np.ndarray, empty_share: np.ndarray, labels: Labels, well_labelled: bool
) -> tuple[np.ndarray, np.ndarray]:
    """The right answer for each candidate, and whether that answer can be trusted.

    Many red cells in BCCD have no label. A candidate without a label is therefore called
    background only if there is another explanation for it: most of it lies inside label boxes,
    so it is a wrong cut through cells that were labelled; or its rim is mostly empty; or the
    annotators boxed nearly everything in this image. The others may well be cells that
    nobody labelled. Teaching them as background would teach the classifier to miss cells, so
    they are left out.
    """
    rbc = _best_overlap(boxes, labels.rbc)
    wbc = _best_overlap(boxes, labels.wbc)
    kinds = np.full(len(boxes), BACKGROUND)
    kinds[rbc >= SAME_CELL["rbc"]] = "rbc"
    kinds[wbc >= SAME_CELL["wbc"]] = "wbc"

    elsewhere = rbc < OTHER_PLACE
    covered = _covered_share(boxes, (*labels.rbc, *labels.wbc, *labels.platelets))
    explained = (covered >= EXPLAINED) | (empty_share >= MOSTLY_EMPTY) | well_labelled
    return kinds, (kinds != BACKGROUND) | (elsewhere & explained)


def _best_overlap(boxes: np.ndarray, labelled) -> np.ndarray:
    if not labelled:
        return np.zeros(len(boxes))
    return box_overlaps(boxes, np.array(labelled, float)).max(axis=1)


def _covered_share(boxes: np.ndarray, labelled, steps: int = 12) -> np.ndarray:
    """Share of each box that lies inside any label box, counted on a 12 x 12 grid of points."""
    inside = np.zeros((len(boxes), steps, steps), bool)
    along = (np.arange(steps) + 0.5) / steps
    x = boxes[:, None, 0] + (boxes[:, None, 2] - boxes[:, None, 0]) * along
    y = boxes[:, None, 1] + (boxes[:, None, 3] - boxes[:, None, 1]) * along
    for x1, y1, x2, y2 in labelled:
        inside |= ((x >= x1) & (x <= x2))[:, None, :] & ((y >= y1) & (y <= y2))[:, :, None]
    return inside.mean(axis=(1, 2))


def lessons(name: str) -> tuple[np.ndarray, np.ndarray]:
    """Usable candidates of one training image: feature table and right answers."""
    cv2.setNumThreads(1)
    image, labels = load_image(name), load_labels(name)
    examined = examine(image, BCCD_CELL_RADIUS)
    well_labelled = label_coverage(image, labels) >= WELL_LABELLED
    empty_share = examined.features["background_within"]
    kinds, usable = teach(examined.boxes, empty_share, labels, well_labelled)
    return examined.table[usable], kinds[usable]


def fit(table: np.ndarray, kinds: np.ndarray) -> HistGradientBoostingClassifier:
    model = HistGradientBoostingClassifier(
        max_iter=150,
        learning_rate=0.08,
        max_leaf_nodes=15,
        min_samples_leaf=30,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=SEED,
    )
    return model.fit(table, kinds)


def train() -> None:
    with ProcessPoolExecutor(max_workers=4) as pool:
        parts = list(pool.map(lessons, split_ids("train"), chunksize=8))
    table = np.concatenate([part for part, _ in parts])
    kinds = np.concatenate([part for _, part in parts])
    for kind, count in zip(*np.unique(kinds, return_counts=True), strict=True):
        print(f"{count:6} examples of {kind}")
    MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump(fit(table, kinds), MODEL_FILE, compress=3)
