import numpy as np

from cellcount.dataset import Labels
from cellcount.train import BACKGROUND, teach

CELL = (100, 100, 200, 200)
NO_BACKGROUND, ALL_BACKGROUND = 0.0, 1.0


def lesson(box, labels, empty_share=NO_BACKGROUND, well_labelled=False):
    kinds, usable = teach(np.array([box], float), np.array([empty_share]), labels, well_labelled)
    return kinds[0] if usable[0] else None


def test_candidates_on_a_label_get_its_kind():
    labels = Labels(rbc=(CELL,), wbc=((300, 100, 500, 300),))
    assert lesson((102, 98, 203, 199), labels) == "rbc"
    assert lesson((310, 120, 490, 290), labels) == "wbc"


def test_a_candidate_between_two_labelled_cells_is_background():
    labels = Labels(rbc=(CELL, (200, 100, 300, 200)), wbc=())
    assert lesson((150, 100, 250, 200), labels) == BACKGROUND


def test_a_half_right_outline_teaches_nothing():
    assert lesson((130, 100, 230, 200), Labels(rbc=(CELL,), wbc=())) is None


def test_an_unlabelled_cell_is_not_taught_as_background():
    labels = Labels(rbc=(CELL,), wbc=())
    assert lesson((300, 300, 400, 400), labels) is None


def test_an_empty_place_is_background_even_when_labels_are_missing():
    labels = Labels(rbc=(CELL,), wbc=())
    assert lesson((300, 300, 400, 400), labels, ALL_BACKGROUND) == BACKGROUND


def test_a_well_labelled_image_is_taken_at_its_word():
    labels = Labels(rbc=(CELL,), wbc=())
    assert lesson((300, 300, 400, 400), labels, well_labelled=True) == BACKGROUND


def test_a_labelled_platelet_is_background():
    labels = Labels(rbc=(), wbc=(), platelets=((300, 300, 340, 340),))
    assert lesson((300, 300, 345, 340), labels) == BACKGROUND
