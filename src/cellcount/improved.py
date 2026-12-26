"""The improved method: propose many candidates, let a trained classifier judge them, keep the best.

stain -> candidates -> features -> classifier -> best candidates that do not overlap
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import cv2
import joblib
import numpy as np

from cellcount.candidates import WORKING_RADIUS, Candidates, find_candidates
from cellcount.features import describe
from cellcount.scale import BCCD_CELL_RADIUS
from cellcount.stain import Stain, measure_stain
from cellcount.types import CountResult, Detection

MODEL_FILE = Path(__file__).parent / "model" / "classifier.joblib"

MIN_SCORE = 0.8
"""Best RBC F1 on the validation images, among 0.3 to 0.95."""
MAX_OVERLAP = 0.3
"""Two cells that overlap more than this (IoU of their boxes) are taken to be the same one."""
LARGEST_SIDE = 1600
"""Limit for the working image, so that a huge photo or a wrong cell radius stays affordable."""


@dataclass(frozen=True, slots=True)
class Examined:
    """All candidates of one image, measured, with geometry in pixels of the input image."""

    outlines: np.ndarray
    boxes: np.ndarray
    features: dict[str, np.ndarray]

    @property
    def table(self) -> np.ndarray:
        """One row per candidate, one column per feature: what the classifier sees."""
        return np.stack(list(self.features.values()), axis=1).astype(np.float32)


def working_stain(image_bgr: np.ndarray, cell_radius: float) -> Stain:
    """The stain of the photo at the size where a red cell has WORKING_RADIUS."""
    height, width = image_bgr.shape[:2]
    scale = min(WORKING_RADIUS / cell_radius, LARGEST_SIDE / max(height, width))
    size = max(1, round(width * scale)), max(1, round(height * scale))
    method = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    return measure_stain(cv2.resize(image_bgr, size, interpolation=method))


def examine(image_bgr: np.ndarray, cell_radius: float) -> Examined:
    """The part that training and counting share."""
    height, width = image_bgr.shape[:2]
    stain = working_stain(image_bgr, cell_radius)
    candidates: Candidates = find_candidates(stain)
    enlarge = width / stain.dye.shape[1], height / stain.dye.shape[0]
    outlines = np.clip((candidates.outlines() + 0.5) * enlarge, 0, (width, height))
    return Examined(
        outlines=outlines,
        boxes=np.concatenate([outlines.min(axis=1), outlines.max(axis=1)], axis=1),
        features=describe(candidates, stain),
    )


@cache
def load_model():
    if not MODEL_FILE.exists():
        raise FileNotFoundError(f"{MODEL_FILE} is missing. Run `uv run cellcount train` first.")
    return joblib.load(MODEL_FILE)


def count_cells(image_bgr: np.ndarray, cell_radius: float = BCCD_CELL_RADIUS) -> CountResult:
    examined = examine(image_bgr, cell_radius)
    if len(examined.boxes) == 0:
        return CountResult(detections=())

    kinds, scores = judge(examined)
    # Candidates that lose against a better one in the same place are the same cell seen
    # twice. What is left below the limit are places the classifier did not believe in.
    found = [
        Detection(
            kind=str(kinds[i]),
            box=tuple(examined.boxes[i].tolist()),
            score=float(scores[i]),
            outline=tuple(map(tuple, examined.outlines[i].tolist())),
        )
        for i in best_without_overlap(examined.boxes, scores)
    ]
    return CountResult(
        detections=tuple(d for d in found if d.score >= MIN_SCORE),
        rejected=tuple(d for d in found if d.score < MIN_SCORE),
    )


def judge(examined: Examined) -> tuple[np.ndarray, np.ndarray]:
    """Which kind of cell each candidate would be, and how much the classifier believes it."""
    model = load_model()
    is_cell = [kind in ("rbc", "wbc") for kind in model.classes_]
    probabilities = model.predict_proba(examined.table)[:, is_cell]
    return model.classes_[is_cell][probabilities.argmax(axis=1)], probabilities.max(axis=1)


def best_without_overlap(boxes: np.ndarray, scores: np.ndarray) -> list[int]:
    """Go from the best score down and keep a box unless it overlaps one already kept."""
    kept: list[int] = []
    for i in np.argsort(-scores, kind="stable"):
        if not (box_overlaps(boxes[i : i + 1], boxes[kept]) > MAX_OVERLAP).any():
            kept.append(int(i))
    return kept


def box_overlaps(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU of every box in `a` with every box in `b`, as a table."""
    top_left = np.maximum(a[:, None, :2], b[None, :, :2])
    bottom_right = np.minimum(a[:, None, 2:], b[None, :, 2:])
    shared = np.clip(bottom_right - top_left, 0, None).prod(axis=2)
    area_a, area_b = ((x[:, 2:] - x[:, :2]).prod(axis=1) for x in (a, b))
    total = area_a[:, None] + area_b[None, :] - shared
    return shared / np.maximum(total, 1e-9)
