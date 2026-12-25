import cv2
import numpy as np
import pytest
from smears import RADIUS, draw_red_cell, draw_white_cell, empty_smear

from cellcount.dataset import load_labels, split_ids
from cellcount.paths import DATA
from cellcount.scale import BCCD_CELL_RADIUS, estimate_cell_radius

LABEL_MARGIN = 1.085
"""Label boxes are a little wider than the cells, and the estimate speaks in label boxes."""


@pytest.fixture(scope="module")
def smear():
    image = empty_smear()
    for x, y in [(80, 90), (230, 80), (330, 105), (90, 330), (200, 400), (175, 230)]:
        draw_red_cell(image, x, y)
    draw_white_cell(image, 450, 300)
    return image


@pytest.mark.parametrize("factor", [1 / 3, 1 / 2, 1, 2])
def test_finds_the_cell_size_at_any_magnification(smear, factor):
    resized = cv2.resize(smear, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    expected = LABEL_MARGIN * RADIUS * factor
    assert estimate_cell_radius(resized) == pytest.approx(expected, rel=0.1)


def test_a_part_of_the_photo_gives_the_same_size(smear):
    expected = LABEL_MARGIN * RADIUS
    assert estimate_cell_radius(smear[:300, :420]) == pytest.approx(expected, rel=0.1)


@pytest.mark.parametrize("shape", [(480, 640), (20, 20), (1, 1)])
def test_without_visible_cells_the_default_is_returned(shape):
    assert estimate_cell_radius(empty_smear(shape[1], shape[0])) == BCCD_CELL_RADIUS


@pytest.mark.skipif(not DATA.exists(), reason="needs `cellcount download`")
def test_default_is_the_median_of_the_training_labels():
    widths = [box[2] - box[0] for name in split_ids("train") for box in load_labels(name).rbc]
    assert np.median(widths) / 2 == BCCD_CELL_RADIUS
