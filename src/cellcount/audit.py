"""How incomplete and inconsistent are the labels of the dataset?

Nothing here uses either counting method, so it may look at every part of the split.
"""

import json
from itertools import combinations
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import remove_small_holes, remove_small_objects

from cellcount.dataset import (
    Labels,
    clean_boxes,
    image_ids,
    load_image,
    parse_annotation,
    raw_boxes,
)
from cellcount.paths import DATA, RESULTS, SPLIT_FILE
from cellcount.types import box_area

WELL_LABELLED = 0.8
"""An image is well labelled if at least this share of its cell area is inside a box.

Chosen by looking at TRAIN images on both sides of several cut-offs. Around 0.8 most whole cells
have a box and what is left over is mainly cells cut by the frame and a few faint ones; below
that, whole clear cells are often missing. A stricter cut-off leaves too few images to compare
methods on. Even above it the labels are not complete.
"""
RED_CELL_AREA = 8500
"""Pixels: a disc of the typical red cell radius, 52."""

SPECK_AREA = 1500
"""Pixels. A platelet is about this small, a red cell (radius ~52) several times bigger."""
HOLE_AREA = 4000
"""Pixels. Enough for the pale centre of a red cell, less than the gaps between cells."""


def cell_mask(image: np.ndarray) -> np.ndarray:
    """Everything darker than the background in green, the channel where stained cells stand out.

    The triangle threshold sits just below the background peak. Otsu would sit between pale and
    dark cells and lose the faint, unlabelled ones, which would make the labels look complete.
    """
    _, dark = cv2.threshold(image[:, :, 1], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_TRIANGLE)
    filled = remove_small_holes(dark.astype(bool), max_size=HOLE_AREA)
    return remove_small_objects(filled, max_size=SPECK_AREA)


def labelled_mask(shape: tuple[int, ...], labels: Labels) -> np.ndarray:
    inside = np.zeros(shape[:2], bool)
    for x1, y1, x2, y2 in (*labels.rbc, *labels.wbc, *labels.platelets):
        inside[int(y1) : int(y2), int(x1) : int(x2)] = True
    return inside


def label_coverage(image_bgr: np.ndarray, labels: Labels) -> float:
    """Share of the cell-coloured area that lies inside some label box, 0 to 1."""
    cells = cell_mask(image_bgr)
    if not cells.any():
        return 1.0
    return float(labelled_mask(image_bgr.shape, labels)[cells].mean())


def _dropped_boxes(xmls: list[str]) -> dict[str, dict[str, int]]:
    empty = {"RBC": 0, "WBC": 0, "Platelets": 0}
    twice = dict(empty)
    for xml in xmls:
        for name, boxes in raw_boxes(xml).items():
            no_area = sum(box_area(box) == 0 for box in boxes)
            empty[name] += no_area
            twice[name] += len(boxes) - no_area - len(clean_boxes(boxes))
    return {"empty": empty, "labelled_twice": twice}


def _summary(coverage: list[float]) -> dict[str, float]:
    summary = {"images": len(coverage), "well_labelled": sum(c >= WELL_LABELLED for c in coverage)}
    if coverage:
        quartiles = np.percentile(coverage, [0, 25, 50, 75, 100])
        names = ("min", "lower_quartile", "median", "upper_quartile", "max")
        summary |= {name: round(float(q), 3) for name, q in zip(names, quartiles, strict=True)}
    return summary


def _official_lists(root: Path, pairs: list[tuple[str, str]]) -> dict:
    """What the dataset's own train+val / test division does with photos of the same field."""
    test = set((root / "lists" / "test.txt").read_text().split())
    trainval = set((root / "lists" / "trainval.txt").read_text().split())
    across = [(a, b) for a, b in pairs if {a, b} & test and {a, b} & trainval]
    return {
        "images": {"test": len(test), "trainval": len(trainval)},
        "same_field_pairs_across_test_boundary": len(across),
        "test_images_with_a_partner_in_trainval": len({n for pair in across for n in pair} & test),
    }


def audit(root: Path, split: dict) -> dict:
    """Everything that is known about the labels, ready to be written as JSON."""
    names = image_ids(root)
    xmls = [(root / "annotations" / f"{name}.xml").read_text() for name in names]
    raw = {"RBC": 0, "WBC": 0, "Platelets": 0}
    coverage: dict[str, float] = {}
    unlabelled_red, no_white = [], []
    for name, xml in zip(names, xmls, strict=True):
        for kind, boxes in raw_boxes(xml).items():
            raw[kind] += len(boxes)
        image, labels = load_image(name, root), parse_annotation(xml)
        coverage[name] = label_coverage(image, labels)
        outside = cell_mask(image) & ~labelled_mask(image.shape, labels)
        if not labels.rbc and outside.sum() >= RED_CELL_AREA:
            unlabelled_red.append(name)
        if not labels.wbc:
            no_white.append(name)

    groups = split["same_field_groups"]
    pairs = [pair for group in groups for pair in combinations(group, 2)]
    return {
        "images": len(names),
        "raw_boxes": raw,
        "dropped_boxes": _dropped_boxes(xmls),
        "cells_visible_but_no_rbc_label": unlabelled_red,
        "no_wbc_label": no_white,
        "well_labelled_threshold": WELL_LABELLED,
        "coverage": {
            part: _summary([coverage[n] for n in part_names])
            for part, part_names in split["parts"].items()
        },
        "same_field": {"groups": groups, "images": sum(map(len, groups)), "pairs": len(pairs)},
        "official_lists": _official_lists(root, pairs),
    }


def write_audit(
    root: Path = DATA, split_file: Path = SPLIT_FILE, out: Path = RESULTS / "label_audit.json"
) -> None:
    report = audit(root, json.loads(split_file.read_text()))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1) + "\n")
