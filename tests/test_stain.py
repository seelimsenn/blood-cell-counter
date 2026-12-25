import numpy as np
import pytest
from smears import RADIUS, draw_red_cell, draw_white_cell, empty_smear

from cellcount.stain import measure_stain


@pytest.fixture
def smear():
    image = empty_smear()
    draw_red_cell(image, 120, 120)
    draw_red_cell(image, 120, 330)
    draw_white_cell(image, 420, 240)
    return image


def test_background_is_zero_and_a_red_cell_is_one(smear):
    stain = measure_stain(smear)
    assert stain.dye[20:60, 250:300].mean() == pytest.approx(0, abs=0.1)
    ring = 120 - 2 * RADIUS // 3
    assert stain.dye[ring - 4 : ring + 4, 116:124].mean() == pytest.approx(1, abs=0.15)


def test_only_the_white_cell_is_purple(smear):
    stain = measure_stain(smear)
    purple = stain.purple > 0.5
    assert purple[240, 420]
    assert not purple[:, :250].any()


def test_a_darker_or_tinted_photo_gives_the_same_stain(smear):
    tinted = (smear * np.array([0.8, 0.7, 0.75])).astype(np.uint8)
    assert np.abs(measure_stain(tinted).dye - measure_stain(smear).dye).mean() < 0.05


def test_noise_on_a_blank_image_is_not_blown_up_into_stain():
    assert np.abs(measure_stain(empty_smear()).dye).max() < 0.5
