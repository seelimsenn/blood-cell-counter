import cv2
import numpy as np
import pytest
from smears import draw_platelet, draw_red_cell, draw_white_cell, empty_smear

from cellcount.improved import MAX_OVERLAP, best_without_overlap, box_overlaps, count_cells
from cellcount.types import iou

RED_CELLS = [(80, 90), (230, 80), (330, 105), (90, 330), (200, 400)]


@pytest.fixture(scope="module")
def smear():
    image = empty_smear()
    for x, y in RED_CELLS:
        draw_red_cell(image, x, y)
    draw_white_cell(image, 450, 300)
    draw_platelet(image, 520, 100)
    draw_platelet(image, 230, 240)
    return image


def test_counts_red_and_white_cells_but_not_platelets(smear):
    result = count_cells(smear)
    assert (result.count("rbc"), result.count("wbc")) == (len(RED_CELLS), 1)


def test_finds_the_same_cells_in_a_smaller_photo(smear):
    small = cv2.resize(smear, None, fx=1 / 3, fy=1 / 3, interpolation=cv2.INTER_AREA)
    result = count_cells(small, cell_radius=52.5 / 3)
    assert (result.count("rbc"), result.count("wbc")) == (len(RED_CELLS), 1)


def test_detections_are_drawable_and_lie_where_the_cells_are(smear):
    red = [d for d in count_cells(smear).detections if d.kind == "rbc"]
    for x, y in RED_CELLS:
        assert max(iou(d.box, (x - 48, y - 48, x + 48, y + 48)) for d in red) > 0.8
    for d in red:
        xs, ys = zip(*d.outline, strict=True)
        assert len(d.outline) <= 60
        assert d.box == (min(xs), min(ys), max(xs), max(ys))
        assert 0 <= d.box[0] and d.box[2] <= 640 and 0 <= d.box[1] and d.box[3] <= 480


def test_rejected_candidates_are_other_places_with_lower_scores(smear):
    result = count_cells(smear)
    assert result.rejected
    assert max(d.score for d in result.rejected) < min(d.score for d in result.detections)
    for dropped in result.rejected:
        assert all(iou(dropped.box, kept.box) <= MAX_OVERLAP for kept in result.detections)


def test_counting_twice_gives_the_same_result(smear):
    assert count_cells(smear) == count_cells(smear)


@pytest.mark.parametrize("shape", [(480, 640), (20, 20), (1, 1), (1, 300)])
def test_blank_images_have_no_cells(shape):
    assert count_cells(empty_smear(shape[1], shape[0])).detections == ()


def test_black_and_random_images_do_not_fail():
    noise = np.random.default_rng(0).integers(0, 256, (200, 300, 3), np.uint8)
    for image in (np.zeros((200, 300, 3), np.uint8), noise):
        count_cells(image)


def test_red_cells_are_still_found_without_colour(smear):
    gray = cv2.cvtColor(cv2.cvtColor(smear, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    assert count_cells(gray).count("rbc") >= len(RED_CELLS)


def test_a_huge_photo_is_reduced_first(smear):
    huge = cv2.resize(smear, (6400, 4800), interpolation=cv2.INTER_LINEAR)
    result = count_cells(huge, cell_radius=525)
    assert (result.count("rbc"), result.count("wbc")) == (len(RED_CELLS), 1)
    count_cells(huge)  # a wrong radius must not make it run out of memory or time


def test_best_box_wins_over_those_it_overlaps():
    boxes = np.array([[0, 0, 100, 100], [10, 0, 110, 100], [90, 0, 190, 100]], float)
    assert best_without_overlap(boxes, np.array([0.8, 0.9, 0.7])) == [1, 2]


def test_box_overlaps_agrees_with_iou():
    a = [(0, 0, 10, 10), (5, 5, 20, 12)]
    b = [(3, 3, 8, 30), (50, 50, 60, 60), (0, 0, 10, 10)]
    expected = np.array([[iou(x, y) for y in b] for x in a])
    assert box_overlaps(np.array(a, float), np.array(b, float)) == pytest.approx(expected)
