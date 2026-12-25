"""How large is a red cell in this image? Every size in the project is relative to that."""

import cv2
import numpy as np

from cellcount.candidates import cast_votes, edge_points, local_peaks
from cellcount.stain import measure_stain

BCCD_CELL_RADIUS = 52.5
"""Median half-width in pixels of the red cell boxes in the BCCD training images."""

SIDE = 400
RADII = np.geomspace(4, 100, 36)
"""Radii to try, in pixels of an image whose longer side is SIDE: 1 to 25 % of that side."""
LABEL_MARGIN = 1.085
"""The annotators drew their boxes a little wider than the cells. Median over the training images
of the label half-width divided by the radius found here."""


def estimate_cell_radius(image_bgr: np.ndarray) -> float:
    """Try many radii and take the one at which edges agree best on where the centres are.

    At the true radius the votes of a whole rim meet in one point, at any other radius they
    spread over a ring. White cells are ignored by looking only at stain that is not purple.
    Returns the BCCD default if nothing in the image looks like a cell.
    """
    scale = SIDE / max(image_bgr.shape[:2])
    size = [max(1, round(side * scale)) for side in image_bgr.shape[1::-1]]
    method = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    stain = measure_stain(cv2.resize(image_bgr, size, interpolation=method))
    red_cells = np.maximum(stain.dye - np.maximum(stain.purple, 0), 0)

    x, y, inward_x, inward_y, _ = _sharpest(edge_points(red_cells, faintest=0.045), size)
    edges = x, y, inward_x, inward_y, np.ones(len(x))
    evidence = [_agreement(edges, radius, red_cells.shape) for radius in RADII]
    if max(evidence) == 0:
        return BCCD_CELL_RADIUS
    return float(LABEL_MARGIN * RADII[np.argmax(evidence)] / scale)


def _sharpest(edges: tuple[np.ndarray, ...], size: list[int]) -> tuple[np.ndarray, ...]:
    """Thin the edges to one pixel, so that the votes of a rim can be counted."""
    x, y, inward_x, inward_y, strength = edges
    padded = np.zeros((size[1] + 2, size[0] + 2), np.float32)
    padded[y + 1, x + 1] = strength
    step_x, step_y = np.rint(inward_x).astype(int), np.rint(inward_y).astype(int)
    further_in = padded[y + 1 + step_y, x + 1 + step_x]
    further_out = padded[y + 1 - step_y, x + 1 - step_x]
    sharpest = (strength >= further_in) & (strength > further_out)
    return tuple(values[sharpest] for values in edges)


def _agreement(edges: tuple[np.ndarray, ...], radius: float, shape: tuple[int, int]) -> float:
    """How much of the image is explained by round cells of this radius."""
    blur = max(1.0, 0.15 * radius)  # cells are not perfect circles
    votes = cv2.GaussianBlur(cast_votes(edges, radius, shape, margin=int(radius)), (0, 0), blur)
    # A complete rim casts 2 * pi votes (each weighs 1 / radius), and the blur spreads them
    # over 2 * pi * blur**2 pixels. So this is the share of the rim that agrees on a centre:
    rim_share = np.minimum(votes * blur**2, 1)
    x, y = local_peaks(rim_share, distance=int(radius), lowest=0.2)
    # Large circles collect more accidental votes, so the size counts for less than the area.
    return float((rim_share[y, x] ** 2).sum() * radius**1.5)
