"""Compare what a method found with what the annotators labelled."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import get_args

import numpy as np
from scipy.optimize import linear_sum_assignment

from cellcount.dataset import Labels
from cellcount.types import Box, CountResult, Detection, Kind, iou


@dataclass(frozen=True, slots=True)
class Score:
    labelled: int
    counted: int
    tp: int
    fp: int
    fn: int
    precision: float
    recall: float
    f1: float
    count_mae: float
    """Mean over images of |counted - labelled|."""
    count_bias: float
    """Mean over images of counted - labelled: positive means the method counts too many."""


def match(
    detections: Sequence[Detection], boxes: Sequence[Box], min_iou: float = 0.5
) -> list[tuple[int, int]]:
    """Pair detections with label boxes, one to one, as (detection index, box index).

    As many pairs as possible are made, and among those the set with the largest total IoU.
    """
    if not detections or not boxes:
        return []
    overlap = np.array([[iou(d.box, box) for box in boxes] for d in detections])
    allowed = overlap >= min_iou
    # One more pair must always be worth more than any gain in IoU among the others.
    pair_bonus = min(overlap.shape) + 1
    rows, columns = linear_sum_assignment(
        np.where(allowed, pair_bonus + overlap, 0.0), maximize=True
    )
    return [(int(r), int(c)) for r, c in zip(rows, columns, strict=True) if allowed[r, c]]


def _ratio(tp: int, total: int, nothing_to_get_wrong: bool) -> float:
    """tp / total; with nothing to divide by, 1 only if the other side is empty too."""
    if total:
        return tp / total
    return 1.0 if nothing_to_get_wrong else 0.0


def _score_kind(results: Sequence[tuple[CountResult, Labels]], kind: Kind) -> Score:
    tp = 0
    counted, labelled = [], []
    for result, labels in results:
        detections = [d for d in result.detections if d.kind == kind]
        boxes = getattr(labels, kind)
        tp += len(match(detections, boxes))
        counted.append(len(detections))
        labelled.append(len(boxes))
    total_counted, total_labelled = sum(counted), sum(labelled)
    both_empty = total_counted == 0 and total_labelled == 0
    errors = np.subtract(counted, labelled)
    return Score(
        labelled=total_labelled,
        counted=total_counted,
        tp=tp,
        fp=total_counted - tp,
        fn=total_labelled - tp,
        precision=_ratio(tp, total_counted, both_empty),
        recall=_ratio(tp, total_labelled, both_empty),
        f1=_ratio(2 * tp, total_counted + total_labelled, both_empty),
        count_mae=float(np.abs(errors).mean()),
        count_bias=float(errors.mean()),
    )


def score(results: Sequence[tuple[CountResult, Labels]]) -> dict[Kind, Score]:
    """Precision, recall and F1 pooled over all cells; count errors averaged over images."""
    if not results:
        raise ValueError("There are no images to score.")
    return {kind: _score_kind(results, kind) for kind in get_args(Kind)}
