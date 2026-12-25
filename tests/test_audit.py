import json

import cv2
import numpy as np
import pytest

from cellcount.audit import audit, label_coverage, write_audit
from cellcount.dataset import Labels

BACKGROUND = (210, 210, 225)
CELL = (160, 130, 200)


def smear(*discs: tuple[int, int, int]) -> np.ndarray:
    """A plain background with red cells at (x, y, radius)."""
    image = np.full((480, 640, 3), BACKGROUND, np.uint8)
    for x, y, radius in discs:
        cv2.circle(image, (x, y), radius, CELL, -1)
    return image


def around(x: int, y: int, radius: int) -> tuple[int, int, int, int]:
    return (x - radius, y - radius, x + radius + 1, y + radius + 1)


LEFT, RIGHT = (150, 200, 50), (450, 200, 50)


def test_coverage_is_the_share_of_cell_area_inside_boxes():
    image = smear(LEFT, RIGHT)
    assert label_coverage(image, Labels(rbc=(), wbc=())) == 0.0
    assert label_coverage(image, Labels(rbc=(around(*LEFT),), wbc=())) == pytest.approx(0.5, 0.01)
    both = Labels(rbc=(around(*LEFT), around(*RIGHT)), wbc=())
    assert label_coverage(image, both) == pytest.approx(1.0)


def test_white_cells_and_platelets_count_as_labelled():
    labels = Labels(rbc=(), wbc=(around(*LEFT),), platelets=(around(*RIGHT),))
    assert label_coverage(smear(LEFT, RIGHT), labels) == pytest.approx(1.0)


def test_the_pale_centre_of_a_red_cell_belongs_to_the_cell():
    image = smear(LEFT, RIGHT)
    cv2.circle(image, RIGHT[:2], 25, BACKGROUND, -1)
    labels = Labels(rbc=(around(*LEFT),), wbc=())
    assert label_coverage(image, labels) == pytest.approx(0.5, 0.01)


def test_small_specks_are_not_cells():
    image = smear(LEFT, (400, 100, 8), (500, 300, 8))
    assert label_coverage(image, Labels(rbc=(around(*LEFT),), wbc=())) == pytest.approx(1.0)


def test_background_enclosed_by_a_ring_of_cells_is_not_filled_in():
    ring = [
        (320 + round(130 * np.cos(a)), 240 + round(130 * np.sin(a)), 50)
        for a in np.linspace(0, 2 * np.pi, 10, endpoint=False)
    ]
    # A box over the enclosed gap only: it holds no cell, so it covers next to nothing.
    gap = Labels(rbc=((270, 190, 370, 290),), wbc=())
    assert label_coverage(smear(*ring), gap) < 0.02


def test_an_image_without_cells_has_nothing_left_unlabelled():
    assert label_coverage(smear(), Labels(rbc=(), wbc=())) == 1.0


def test_a_faint_out_of_focus_cell_still_counts_as_a_cell():
    # These are the cells the annotators tend to skip; missing them would flatter the labels.
    image = smear(LEFT)
    cv2.circle(image, RIGHT[:2], 50, (195, 192, 215), -1)
    cv2.circle(image, (150, 380), 50, (90, 40, 110), -1)  # a dark nucleus pulls Otsu down
    labels = Labels(rbc=(around(*LEFT),), wbc=(around(150, 380, 50),))
    assert label_coverage(image, labels) == pytest.approx(2 / 3, 0.01)


def annotation(*objects: tuple[str, tuple[int, int, int, int]]) -> str:
    xml = "".join(
        f"<object><name>{name}</name><bndbox><xmin>{x1}</xmin><ymin>{y1}</ymin>"
        f"<xmax>{x2}</xmax><ymax>{y2}</ymax></bndbox></object>"
        for name, (x1, y1, x2, y2) in objects
    )
    return f"<annotation>{xml}</annotation>"


@pytest.fixture
def dataset(tmp_path):
    """Three images: fully labelled, labelled badly, and truly empty."""
    for folder in ("images", "annotations", "lists"):
        (tmp_path / folder).mkdir()
    left, right = around(*LEFT), around(*RIGHT)
    contents = {
        "full": (
            smear(LEFT, RIGHT),
            [("RBC", left), ("RBC", left), ("RBC", (5, 5, 5, 5)), ("WBC", right)],
        ),
        "bare": (smear(LEFT, RIGHT), [("Platelets", right)]),
        "empty": (smear(), []),
    }
    for name, (image, objects) in contents.items():
        cv2.imwrite(str(tmp_path / "images" / f"{name}.jpg"), image)
        (tmp_path / "annotations" / f"{name}.xml").write_text(annotation(*objects))
    for part, names in {"train": "empty\n", "val": "", "test": "full\n"}.items():
        (tmp_path / "lists" / f"{part}.txt").write_text(names)
    (tmp_path / "lists" / "trainval.txt").write_text("empty\nbare\n")
    split = {
        "same_field_groups": [["bare", "full"]],
        "parts": {"train": ["full", "bare"], "val": ["empty"], "test": []},
    }
    return tmp_path, split


def test_audit_reports_what_is_wrong_with_the_labels(dataset):
    report = audit(*dataset)
    assert report["images"] == 3
    assert report["raw_boxes"] == {"RBC": 3, "WBC": 1, "Platelets": 1}
    assert report["dropped_boxes"]["empty"] == {"RBC": 1, "WBC": 0, "Platelets": 0}
    assert report["dropped_boxes"]["labelled_twice"] == {"RBC": 1, "WBC": 0, "Platelets": 0}
    assert report["cells_visible_but_no_rbc_label"] == ["bare"]
    assert report["no_wbc_label"] == ["bare", "empty"]


def test_audit_summarises_coverage_per_part(dataset):
    coverage = audit(*dataset)["coverage"]
    assert coverage["train"]["images"] == 2
    assert coverage["train"]["well_labelled"] == 1
    assert coverage["train"]["max"] == pytest.approx(1.0, abs=0.02)
    assert coverage["test"] == {"images": 0, "well_labelled": 0}


def test_audit_counts_fields_that_the_official_lists_put_on_both_sides(dataset):
    report = audit(*dataset)
    assert report["same_field"] == {"groups": [["bare", "full"]], "images": 2, "pairs": 1}
    assert report["official_lists"] == {
        "images": {"test": 1, "trainval": 2},
        "same_field_pairs_across_test_boundary": 1,
        "test_images_with_a_partner_in_trainval": 1,
    }


def test_write_audit_writes_the_same_file_every_time(dataset, tmp_path):
    root, split = dataset
    split_file, out = tmp_path / "split.json", tmp_path / "results" / "label_audit.json"
    split_file.write_text(json.dumps(split))
    write_audit(root, split_file, out)
    first = out.read_bytes()
    write_audit(root, split_file, out)
    assert out.read_bytes() == first
    assert json.loads(first) == audit(root, split)
