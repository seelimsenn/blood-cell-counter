"""The pictures and numbers of the "how it works" page must be the method's own."""

import json

import cv2
import pytest
from smears import draw_red_cell, draw_white_cell, empty_smear

from cellcount import baseline
from cellcount.explain import STORY, facts, steps
from cellcount.improved import count_cells
from cellcount.paths import RESULTS, SAMPLES
from cellcount.scale import BCCD_CELL_RADIUS


@pytest.fixture(scope="module")
def smear():
    image = empty_smear()
    for x, y in [(80, 90), (230, 80), (330, 105), (90, 330), (200, 400)]:
        draw_red_cell(image, x, y)
    draw_white_cell(image, 450, 300)
    return image


def test_the_steps_end_in_what_counting_finds(smear):
    data, pictures = steps(smear, BCCD_CELL_RADIUS)
    fates = [fate for *_, fate in data["candidates"]]
    found = count_cells(smear).detections

    assert fates.count("kept") == len(found)
    assert set(fates) <= {"kept", "doubt", "copy"}
    assert len(fates) > 3 * len(found)  # there is something to sort out
    assert set(pictures) == {"dye", "purple", "votes"}
    assert len({picture.shape[:2] for picture in pictures.values()}) == 1
    assert len(data["star"]["points"]) == 48
    assert data["edges"]


def committed(name):
    return json.loads((STORY / name).read_text())


@pytest.fixture(scope="module")
def story():
    return committed("story.json")


def test_committed_examples_match_the_methods_of_today(story):
    """Retraining or a change to a method must be followed by `cellcount explain`."""
    assert len(story["examples"]) == 6
    for example in story["examples"]:
        image = _read_sample(example["id"])
        for method, count in (("baseline", baseline.count_cells), ("improved", count_cells)):
            found = count(image.copy(), BCCD_CELL_RADIUS).detections
            assert len(example[method]) == len(found), (example["id"], method)
        # every labelled red cell is either matched by a found one or listed as missed
        red = sum(d["kind"] == "rbc" for d in example["improved"])
        matched = red - len(example["extra"])
        assert matched + len(example["missed"]) == example["labels"]["rbc"], example["id"]


def test_committed_count_errors_agree_with_the_test_results(story):
    report = json.loads((RESULTS / "test.json").read_text())["all"]["methods"]
    rows = story["counts"]  # labelled, old count, new count of red cells per test photo
    assert len(rows) == json.loads((RESULTS / "test.json").read_text())["all"]["images"]
    for column, method in ((1, "rescaled"), (2, "improved")):
        error = sum(abs(row[column] - row[0]) for row in rows) / len(rows)
        assert error == pytest.approx(report[method]["rbc"]["count_mae"], abs=1e-4)


def test_committed_pictures_lie_exactly_over_the_photo(story):
    photo = story["steps"]["width"] / story["steps"]["height"]
    for name in ("dye", "purple", "votes"):
        height, width = cv2.imread(str(STORY / f"{name}.jpg")).shape[:2]
        assert width / height == pytest.approx(photo, rel=0.01), name


def test_committed_numbers_about_the_model_and_the_data_are_the_measured_ones(story):
    measured = json.loads((RESULTS / "importance.json").read_text())
    assert story["importance"] == measured["drop_when_shuffled"]
    assert story["model_score"] == measured["with_everything"]
    assert story["data"] == facts()


def _read_sample(name):
    return cv2.imread(str(SAMPLES / f"{name}.jpg"))
