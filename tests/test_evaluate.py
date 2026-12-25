import json

import cv2
import numpy as np
import pytest

from cellcount.evaluate import evaluate, markdown, write_evaluation
from cellcount.types import CountResult, Detection


def every_disc(image: np.ndarray) -> CountResult:
    """A stand-in method: one red cell for every dark disc."""
    dark = (image[:, :, 1] < 180).astype(np.uint8)
    contours, _ = cv2.findContours(dark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = (cv2.boundingRect(c) for c in contours)
    return CountResult(tuple(Detection("rbc", (x, y, x + w, y + h), 1.0) for x, y, w, h in boxes))


def nothing(image: np.ndarray) -> CountResult:
    return CountResult(())


METHODS = {"rescaled": nothing, "improved": every_disc}


@pytest.fixture
def root(tmp_path):
    """ "good" and "also_good" are fully labelled, "poor" has two of its three cells unlabelled."""
    for folder in ("images", "annotations"):
        (tmp_path / folder).mkdir()
    discs = {"good": [100, 300], "also_good": [200], "poor": [100, 300, 500]}
    for name, xs in discs.items():
        image = np.full((480, 640, 3), (210, 210, 225), np.uint8)
        for x in xs:
            cv2.circle(image, (x, 200), 50, (160, 130, 200), -1)
        cv2.imwrite(str(tmp_path / "images" / f"{name}.jpg"), image)
        labelled = xs[:1] if name == "poor" else xs
        xml = "".join(
            f"<object><name>RBC</name><bndbox><xmin>{x - 50}</xmin><ymin>150</ymin>"
            f"<xmax>{x + 51}</xmax><ymax>251</ymax></bndbox></object>"
            for x in labelled
        )
        (tmp_path / "annotations" / f"{name}.xml").write_text(f"<annotation>{xml}</annotation>")
    return tmp_path


NAMES = ["also_good", "good", "poor"]


def test_every_method_is_scored_on_all_and_on_well_labelled_images(root):
    report = evaluate(NAMES, METHODS, root, workers=1)
    everything, well = report["all"], report["well_labelled"]
    assert (everything["images"], well["images"]) == (3, 2)
    found = everything["methods"]["improved"]["rbc"]
    assert (found["labelled"], found["counted"], found["tp"], found["fp"]) == (4, 6, 4, 2)
    assert well["methods"]["improved"]["rbc"]["f1"] == 1.0
    assert well["methods"]["improved"]["rbc"]["f1_interval"] == [1.0, 1.0]
    assert well["methods"]["rescaled"]["rbc"]["f1"] == 0.0


def test_the_paired_difference_is_improved_minus_rescaled(root):
    difference = evaluate(NAMES, METHODS, root, workers=1)["well_labelled"]
    rbc = difference["improved_minus_rescaled"]["rbc"]
    assert rbc["f1"] == {"difference": 1.0, "interval": [1.0, 1.0]}
    assert rbc["count_mae"]["difference"] == -1.5
    low, high = rbc["count_mae"]["interval"]
    assert (low, high) == (-2.0, -1.0)


def test_photos_of_one_field_are_resampled_together(root):
    apart = evaluate(NAMES, METHODS, root, workers=1)["all"]
    together = evaluate(NAMES, METHODS, root, groups=[NAMES], workers=1)["all"]
    assert (apart["fields"], together["fields"]) == (3, 1)
    low, high = apart["methods"]["improved"]["rbc"]["count_mae_interval"]
    assert low < high
    low, high = together["methods"]["improved"]["rbc"]["count_mae_interval"]
    assert low == high


def test_a_subset_without_images_is_reported_as_empty(root):
    assert evaluate(["poor"], METHODS, root, workers=1)["well_labelled"] == {
        "images": 0,
        "fields": 0,
    }


def test_the_table_has_a_row_per_method_and_states_the_difference(root):
    table = markdown(evaluate(NAMES, METHODS, root, workers=1))
    assert "| improved | 4 | 6 |" in table
    assert "| rescaled | 4 | 0 |" in table
    assert "improved minus rescaled" in table


def test_write_evaluation_is_repeatable_with_one_or_several_workers(root, tmp_path, capsys):
    split_file = tmp_path / "split.json"
    split_file.write_text(json.dumps({"same_field_groups": [], "parts": {"val": NAMES}}))

    def written(workers: int) -> bytes:
        out = tmp_path / f"results{workers}"
        write_evaluation("val", METHODS, root, split_file, out, workers)
        return (out / "val.json").read_bytes()

    assert written(1) == written(1) == written(2)
    assert json.loads(written(1))["part"] == "val"
    assert "| improved |" in capsys.readouterr().out
