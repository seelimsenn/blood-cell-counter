import pytest

from cellcount.dataset import Labels
from cellcount.metrics import match, score
from cellcount.types import CountResult, Detection


def box(x: float, y: float = 0, side: float = 100) -> tuple[float, float, float, float]:
    return (x, y, x + side, y + side)


def found(*boxes, kind="rbc") -> list[Detection]:
    return [Detection(kind, b, 1.0) for b in boxes]


def result(*detections) -> CountResult:
    return CountResult(detections=tuple(detections))


def labels(rbc=(), wbc=()) -> Labels:
    return Labels(rbc=tuple(rbc), wbc=tuple(wbc))


def test_match_pairs_each_detection_with_the_box_it_covers():
    assert match(found(box(300), box(0)), [box(0), box(300)]) == [(0, 1), (1, 0)]


def test_match_needs_half_overlap():
    # Shifted by 33 px the IoU is 0.504, by 34 px it is 0.493.
    assert match(found(box(33)), [box(0)]) == [(0, 0)]
    assert match(found(box(34)), [box(0)]) == []


def test_one_box_cannot_be_claimed_twice():
    assert match(found(box(20), box(0)), [box(0)]) == [(1, 0)]


def test_match_prefers_two_pairs_over_one_better_pair():
    # Detection 0 overlaps box 0 best, but it is the only one that can also reach box 1.
    detections = found(box(5), box(-20))
    boxes = [box(0), box(30)]
    assert match(detections, boxes) == [(0, 1), (1, 0)]


@pytest.mark.parametrize(("detections", "boxes"), [([], [box(0)]), (found(box(0)), []), ([], [])])
def test_match_with_nothing_on_one_side_is_empty(detections, boxes):
    assert match(detections, boxes) == []


def test_score_pools_cells_over_images_and_averages_count_errors_per_image():
    first = (result(*found(box(0), box(200), box(600))), labels(rbc=[box(0), box(200)]))
    second = (result(), labels(rbc=[box(0), box(200), box(400), box(600)]))
    rbc = score([first, second])["rbc"]
    assert (rbc.labelled, rbc.counted, rbc.tp, rbc.fp, rbc.fn) == (6, 3, 2, 1, 4)
    assert rbc.precision == pytest.approx(2 / 3)
    assert rbc.recall == pytest.approx(2 / 6)
    assert rbc.f1 == pytest.approx(4 / 9)
    assert rbc.count_mae == pytest.approx((1 + 4) / 2)
    assert rbc.count_bias == pytest.approx((1 - 4) / 2)


def test_score_keeps_the_two_kinds_apart():
    scores = score([(result(*found(box(0), kind="wbc")), labels(rbc=[box(0)]))])
    assert (scores["rbc"].tp, scores["rbc"].fn) == (0, 1)
    assert (scores["wbc"].fp, scores["wbc"].counted) == (1, 1)


def test_nothing_to_find_and_nothing_found_is_perfect():
    wbc = score([(result(), labels())])["wbc"]
    assert (wbc.precision, wbc.recall, wbc.f1, wbc.count_mae) == (1.0, 1.0, 1.0, 0.0)


@pytest.mark.parametrize(
    ("detections", "boxes"), [([], [box(0)]), (found(box(0)), [])], ids=["silent", "invented"]
)
def test_one_empty_side_scores_zero(detections, boxes):
    rbc = score([(result(*detections), labels(rbc=boxes))])["rbc"]
    assert (rbc.precision, rbc.recall, rbc.f1) == (0.0, 0.0, 0.0)


def test_scoring_no_images_is_an_error():
    with pytest.raises(ValueError, match="no images"):
        score([])
