import cv2
import numpy as np
from smears import RADIUS, RED_CELL, draw_red_cell, draw_white_cell, empty_smear

from cellcount.candidates import DIRECTIONS, WORKING_RADIUS, find_candidates, sample_star
from cellcount.stain import measure_stain
from cellcount.types import iou

SHRINK = WORKING_RADIUS / 52.5


def candidates_of(image):
    height, width = image.shape[:2]
    size = round(width * SHRINK), round(height * SHRINK)
    small = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    return find_candidates(measure_stain(small)), size


def best_iou(image, box) -> float:
    candidates, (width, height) = candidates_of(image)
    found = candidates.boxes(width, height) / SHRINK
    return max((iou(tuple(b), box) for b in found), default=0.0)


def square(x, y, radius):
    return x - radius, y - radius, x + radius, y + radius


def test_blank_image_has_no_candidates():
    assert len(candidates_of(empty_smear())[0].x) == 0


def test_touching_red_cells_are_proposed_separately():
    image = empty_smear()
    draw_red_cell(image, 250, 240)
    draw_red_cell(image, 335, 240)
    assert best_iou(image, square(250, 240, RADIUS)) > 0.8
    assert best_iou(image, square(335, 240, RADIUS)) > 0.8


def test_cell_cut_by_the_border_is_proposed():
    image = empty_smear()
    draw_red_cell(image, 5, 240)
    assert best_iou(image, (0, 240 - RADIUS, 5 + RADIUS, 240 + RADIUS)) > 0.8


def test_outline_follows_a_long_cell_instead_of_a_circle():
    image = empty_smear()
    cv2.ellipse(image, (320, 240), (62, 36), 30, 0, 360, RED_CELL, -1, cv2.LINE_AA)
    truth = np.zeros((480, 640), np.uint8)
    cv2.ellipse(truth, (320, 240), (62, 36), 30, 0, 360, 1, -1)

    def overlap(outline):
        drawn = np.zeros_like(truth)
        cv2.fillPoly(drawn, [np.rint(outline / SHRINK).astype(np.int32)], 1)
        return (drawn & truth).sum() / (drawn | truth).sum()

    candidates, _ = candidates_of(image)
    assert max(overlap(outline) for outline in candidates.outlines()) > 0.9


def test_white_cell_is_proposed_with_its_cytoplasm():
    image = empty_smear()
    draw_white_cell(image, 320, 240, radius=85)
    assert best_iou(image, square(320, 240, 85)) > 0.8


def test_touching_white_cells_are_also_proposed_one_by_one():
    image = empty_smear()
    draw_white_cell(image, 230, 240, radius=75)
    draw_white_cell(image, 375, 240, radius=75)
    assert best_iou(image, square(230, 240, 75)) > 0.7
    assert best_iou(image, square(375, 240, 75)) > 0.7


def test_more_candidates_than_one_opencv_map_can_hold_are_read_alike():
    """cv2.remap takes fewer than 32767 rows; a photo full of dots has more candidates."""
    image = np.random.default_rng(0).random((60, 80), np.float32)
    x = np.linspace(0, 79, 40_000, dtype=np.float32)
    y = np.linspace(0, 59, 40_000, dtype=np.float32)
    distances = np.arange(3, dtype=np.float32)

    values, inside = sample_star(image, x, y, distances)
    last, last_inside = sample_star(image, x[-5:], y[-5:], distances)

    assert values.shape == inside.shape == (40_000, DIRECTIONS, 3)
    np.testing.assert_array_equal(values[-5:], last)
    np.testing.assert_array_equal(inside[-5:], last_inside)
