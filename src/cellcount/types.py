"""The small vocabulary every part of the project shares."""

from dataclasses import dataclass
from typing import Literal

Kind = Literal["rbc", "wbc"]
Box = tuple[float, float, float, float]
"""x1, y1, x2, y2 in pixels of the input image."""


@dataclass(frozen=True, slots=True)
class Detection:
    kind: Kind
    box: Box
    score: float
    """0 to 1. The baseline has no notion of confidence and always says 1."""
    outline: tuple[tuple[float, float], ...] = ()
    """Closed polygon to draw, in the same pixels as `box`."""


@dataclass(frozen=True, slots=True)
class CountResult:
    detections: tuple[Detection, ...]
    rejected: tuple[Detection, ...] = ()
    """Candidates the method looked at and dropped, kept so the interface can show them."""

    def count(self, kind: Kind) -> int:
        return sum(d.kind == kind for d in self.detections)


def box_area(box: Box) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def iou(a: Box, b: Box) -> float:
    """Intersection over union: 0 for boxes that do not touch, 1 for identical ones."""
    shared = box_area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
    total = box_area(a) + box_area(b) - shared
    return shared / total if total > 0 else 0.0
