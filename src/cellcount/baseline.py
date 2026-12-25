"""The hand-tuned method this project started from: Hough circles plus fixed thresholds.

The steps, their order, the constants and the rounding are those of the original script. They
were tuned on one 504x331 photo, and keeping them unchanged is the point of a baseline.
"""

from typing import Literal, NamedTuple, get_args

import cv2
import numpy as np

from cellcount.scale import BCCD_CELL_RADIUS
from cellcount.types import CountResult, Detection, Kind

Variant = Literal["original", "fixed", "rescaled"]

TUNED_CELL_RADIUS = 18.1
"""Typical red cell radius in the photo the constants were tuned on, measured with
`scale.estimate_cell_radius`. That is the same unit as BCCD_CELL_RADIUS (half a label box), so
the two can be divided. `cellcount sweep` shows how much the baseline depends on this number."""
LARGEST_SIDE = 2400
"""Rescaling never makes the image larger than this: a tiny `cell_radius` would otherwise ask
for gigabytes of memory."""

BACKGROUND_GRAY = 210
WBC_GRAY_MAX = 143
WBC_WHITE_MAX = 0.26
WBC_MIN_RADIUS = 18
WBC_MERGE_DISTANCE = 50
RBC_MERGE_DISTANCE = 20
WBC_MARGIN = 15
RBC_CAP_WITHOUT_CELLS = 30

OUTLINE_POINTS = 48


class Circle(NamedTuple):
    x: int
    y: int
    r: int
    gray_mean: float


def count_cells(
    image_bgr: np.ndarray,
    cell_radius: float = BCCD_CELL_RADIUS,
    variant: Variant = "rescaled",
    tuned_radius: float = TUNED_CELL_RADIUS,
) -> CountResult:
    """Count cells the original way.

    original: as first written, including a slip that discards the morphological opening.
    fixed:    the same with that one line corrected.
    rescaled: fixed, on an image resized so that a red cell has the size the constants expect.
              Only this variant looks at `cell_radius` and `tuned_radius`.
    """
    if variant not in get_args(Variant):
        raise ValueError(f"variant must be one of {get_args(Variant)}, not {variant!r}")

    height, width = image_bgr.shape[:2]
    scale = 1.0
    if variant == "rescaled":
        scale = min(tuned_radius / cell_radius, LARGEST_SIDE / max(height, width))
        size = max(1, round(width * scale)), max(1, round(height * scale))
        image_bgr = cv2.resize(image_bgr, size, interpolation=cv2.INTER_AREA)

    rbc, wbc, dropped = _find(image_bgr, open_first=variant != "original")

    def detections(kind: Kind, circles: list[Circle]) -> list[Detection]:
        return [_detection(kind, c, scale, width, height) for c in circles]

    return CountResult(
        detections=(*detections("rbc", rbc), *detections("wbc", wbc)),
        rejected=tuple(detections("rbc", dropped)),
    )


def _find(
    image_bgr: np.ndarray, open_first: bool
) -> tuple[list[Circle], list[Circle], list[Circle]]:
    """Red cells, white cells and dropped circles, sized as the original script draws them."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    light = _light_mask(gray, open_first)
    blurred = cv2.GaussianBlur(gray, (9, 9), 2)
    found = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=24,
        param1=45,
        param2=24,
        minRadius=11,
        maxRadius=45,
    )
    if found is None:
        return [], [], []

    rbc, wbc, dropped = [], [], []
    for x, y, r in found[0]:
        x, y, r = int(x), int(y), int(r)
        middle = np.s_[max(0, y - r // 2) : y + r // 2, max(0, x - r // 2) : x + r // 2]
        if gray[middle].size == 0:
            continue
        circle = Circle(x, y, r, float(gray[middle].mean()))
        light_share = np.mean(light[middle] == 255)
        if circle.gray_mean > BACKGROUND_GRAY:
            dropped.append(circle)
        elif circle.gray_mean < WBC_GRAY_MAX and light_share < WBC_WHITE_MAX and r > WBC_MIN_RADIUS:
            wbc.append(circle)
        else:
            rbc.append(circle)

    wbc, duplicates = _spread_out(sorted(wbc, key=lambda c: c.gray_mean), WBC_MERGE_DISTANCE)
    dropped += duplicates
    rbc, duplicates = _spread_out(sorted(rbc, key=lambda c: -c.r), RBC_MERGE_DISTANCE)
    dropped += duplicates

    outside = []
    for cell in rbc:
        inside_wbc = any(_distance(cell, white) < white.r + WBC_MARGIN for white in wbc)
        (dropped if inside_wbc else outside).append(cell)

    # The script never boxed anything, it drew circles: red cells capped at 1.3 times the
    # median radius, white cells 8 px larger than found. Those circles are what gets scored.
    cap = RBC_CAP_WITHOUT_CELLS
    if outside:
        cap = int(int(np.median([c.r for c in outside])) * 1.3)
    return (
        [c._replace(r=min(c.r, cap)) for c in outside],
        [c._replace(r=c.r + 8) for c in wbc],
        dropped,
    )


def _light_mask(gray: np.ndarray, open_first: bool) -> np.ndarray:
    """255 where Otsu calls a pixel light. The opening removes light specks inside dark cells."""
    _, light = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    if open_first:
        light = cv2.morphologyEx(light, cv2.MORPH_OPEN, kernel, iterations=2)
    # The original passed the unopened mask to this line, which made its opening pointless.
    return cv2.morphologyEx(light, cv2.MORPH_CLOSE, kernel, iterations=1)


def _spread_out(circles: list[Circle], distance: float) -> tuple[list[Circle], list[Circle]]:
    """Keep circles in the given order, dropping any too close to one already kept."""
    kept, dropped = [], []
    for circle in circles:
        too_close = any(_distance(circle, other) < distance for other in kept)
        (dropped if too_close else kept).append(circle)
    return kept, dropped


def _distance(a: Circle, b: Circle) -> float:
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def _detection(kind: Kind, circle: Circle, scale: float, width: int, height: int) -> Detection:
    angles = np.linspace(0, 2 * np.pi, OUTLINE_POINTS, endpoint=False)
    xs = np.clip((circle.x + circle.r * np.cos(angles)) / scale, 0, width)
    ys = np.clip((circle.y + circle.r * np.sin(angles)) / scale, 0, height)
    return Detection(
        kind=kind,
        box=(float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())),
        score=1.0,
        outline=tuple(zip(xs.tolist(), ys.tolist(), strict=True)),
    )
