import json

import cv2
import numpy as np

from cellcount.samples import choose, write_samples


def test_choose_takes_evenly_spaced_images_by_red_cell_count():
    counts = {f"i{n:02}": n for n in range(11)}
    coverage = dict.fromkeys(counts, 1.0)
    assert choose(counts, coverage, [], count=6) == ["i00", "i02", "i04", "i06", "i08", "i10"]


def test_choose_skips_badly_labelled_images_and_repeats_of_a_field():
    counts = {"a": 1, "b": 2, "c": 3, "d": 4}
    coverage = {"a": 1.0, "b": 0.1, "c": 1.0, "d": 1.0}
    assert choose(counts, coverage, [["c", "d"]], count=2) == ["a", "c"]


def test_write_samples_copies_image_and_labels_of_the_test_part(tmp_path):
    for folder in ("images", "annotations"):
        (tmp_path / folder).mkdir()
    for name in ("a", "b"):
        cv2.imwrite(str(tmp_path / "images" / f"{name}.jpg"), np.full((60, 80, 3), 200, np.uint8))
        (tmp_path / "annotations" / f"{name}.xml").write_text("<annotation/>")
    split_file = tmp_path / "split.json"
    split_file.write_text(json.dumps({"same_field_groups": [], "parts": {"test": ["a"]}}))

    out = tmp_path / "samples"
    assert write_samples(tmp_path, split_file, out, count=1) == ["a"]
    assert sorted(p.name for p in out.iterdir()) == ["a.jpg", "a.xml"]
