import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

from cellcount.splits import assign, group_overlapping


def slide(seed: int) -> np.ndarray:
    noise = np.random.default_rng(seed).normal(size=(900, 1200))
    field = gaussian_filter(noise, 14)
    return ((field - field.min()) / np.ptp(field) * 255).astype(np.uint8)


def test_shifted_photos_of_the_same_field_end_up_in_one_group():
    a, b = slide(1), slide(2)
    images = {
        "a1": a[100:580, 100:740],
        "b1": b[100:580, 100:740],
        "a2": a[180:660, 260:900],
    }
    assert group_overlapping(images) == [["a1", "a2"], ["b1"]]


def test_groups_chain_through_a_shared_neighbour():
    a = slide(3)
    images = {
        "left": a[0:480, 0:640],
        "middle": a[0:480, 280:920],
        "right": a[0:480, 560:1200],
    }
    assert group_overlapping(images) == [["left", "middle", "right"]]


def test_a_large_shift_is_found_even_when_the_strongest_peak_is_wrong():
    """BloodImage_00364 and 00409 share a corner; their best single peak is a false one."""
    from cellcount.dataset import image_ids, load_image

    names = ["BloodImage_00364", "BloodImage_00409"]
    try:
        available = image_ids()
    except FileNotFoundError:
        pytest.skip("needs the full dataset: uv run cellcount download")
    assert set(names) <= set(available)
    assert group_overlapping({n: load_image(n) for n in names}) == [names]


def groups() -> list[list[str]]:
    return [[f"p{i}a", f"p{i}b"] for i in range(10)] + [[f"s{i}"] for i in range(80)]


def test_assign_never_divides_a_group():
    split = assign(groups(), seed=42)
    where = {name: part for part, names in split.items() for name in names}
    assert all(where[f"p{i}a"] == where[f"p{i}b"] for i in range(10))


def test_assign_is_complete_repeatable_and_close_to_the_requested_sizes():
    split = assign(groups(), seed=42)
    assert split == assign(groups(), seed=42)
    assert split != assign(groups(), seed=43)
    names = [n for part in split.values() for n in part]
    assert sorted(names) == sorted(n for g in groups() for n in g)
    assert abs(len(split["train"]) - 60) <= 2
    assert abs(len(split["val"]) - 20) <= 2
    assert abs(len(split["test"]) - 20) <= 2
