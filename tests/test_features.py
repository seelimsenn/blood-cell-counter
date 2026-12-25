import cv2
import numpy as np
import pytest
from smears import RED_CELL, draw_red_cell, draw_white_cell, empty_smear

from cellcount.candidates import ANGLES, Candidates
from cellcount.features import describe
from cellcount.stain import measure_stain

RADIUS = 26


def circle(x, y, radius=RADIUS) -> Candidates:
    one = np.ones(1, np.float32)
    return Candidates(x * one, y * one, np.full((1, len(ANGLES)), radius, np.float32), one)


def describe_circle(image, x, y, radius=RADIUS) -> dict[str, float]:
    features = describe(circle(x, y, radius), measure_stain(image))
    return {name: float(values[0]) for name, values in features.items()}


@pytest.fixture
def smear():
    image = empty_smear(320, 240)
    draw_red_cell(image, 80, 80, RADIUS)
    draw_red_cell(image, 122, 80, RADIUS)
    draw_white_cell(image, 240, 150, 45)
    return image


def test_edge_support_tells_a_cell_from_a_misplaced_circle(smear):
    assert describe_circle(smear, 80, 80)["edge_median"] > 0.1
    assert describe_circle(smear, 101, 80)["edge_median"] < 0.05


def test_purple_tells_white_cells_from_red_ones(smear):
    assert describe_circle(smear, 240, 150, 45)["purple_0.4"] > 0.5
    assert abs(describe_circle(smear, 80, 80)["purple_0.4"]) < 0.2


def test_features_do_not_change_when_the_photo_is_turned(smear):
    turned = cv2.rotate(smear, cv2.ROTATE_90_CLOCKWISE)
    upright = describe_circle(smear, 80, 80)
    rotated = describe_circle(turned, 239 - 80, 80)
    assert rotated == pytest.approx(upright, abs=0.06)


def test_elongation_is_measured():
    image = empty_smear(320, 240)
    cv2.ellipse(image, (160, 120), (34, 20), 0, 0, 360, RED_CELL, -1)
    ellipse = 34 * 20 / np.hypot(20 * np.cos(ANGLES), 34 * np.sin(ANGLES))
    long = Candidates(*(np.ones(1, np.float32) * v for v in (160, 120)), ellipse[None], np.ones(1))
    assert describe(long, measure_stain(image))["elongation"][0] > 0.2
    assert describe_circle(image, 160, 120)["elongation"] == pytest.approx(0, abs=0.01)


def test_part_outside_the_image_is_measured_and_not_mistaken_for_cell():
    image = empty_smear(320, 240)
    draw_red_cell(image, 0, 120, RADIUS)
    cut, whole = describe_circle(image, 0, 120), describe_circle(image, 160, 120)
    assert cut["outside"] == pytest.approx(0.5, abs=0.05)
    assert whole["outside"] == 0


def test_nothing_visible_gives_no_warning():
    features = describe(circle(5, 5, 60), measure_stain(empty_smear(10, 10)))
    assert np.isnan(features["edge_median"][0])
