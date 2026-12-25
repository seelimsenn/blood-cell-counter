"""Pick the example images that ship with the project, by a rule rather than by eye.

Run with `uv run python -m cellcount.samples`.
"""

import json
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from cellcount.audit import WELL_LABELLED, label_coverage
from cellcount.dataset import load_image, load_labels
from cellcount.paths import DATA, SAMPLES, SPLIT_FILE

COUNT = 6


def choose(
    rbc_counts: Mapping[str, int],
    coverage: Mapping[str, float],
    groups: Sequence[Sequence[str]],
    count: int = COUNT,
) -> list[str]:
    """Well-labelled images, one per field, evenly spaced from fewest to most red cells."""
    group_of = {name: number for number, group in enumerate(groups) for name in group}
    one_per_field: dict[object, str] = {}
    for name in sorted(rbc_counts):
        if coverage[name] >= WELL_LABELLED:
            one_per_field.setdefault(group_of.get(name, name), name)
    ranked = sorted(one_per_field.values(), key=lambda name: (rbc_counts[name], name))
    if len(ranked) < count:
        raise ValueError(f"Only {len(ranked)} images qualify, {count} are needed.")
    return [ranked[round(float(i))] for i in np.linspace(0, len(ranked) - 1, count)]


def write_samples(
    root: Path = DATA, split_file: Path = SPLIT_FILE, out: Path = SAMPLES, count: int = COUNT
) -> list[str]:
    split = json.loads(split_file.read_text())
    labels = {name: load_labels(name, root) for name in split["parts"]["test"]}
    names = choose(
        {name: len(found.rbc) for name, found in labels.items()},
        {name: label_coverage(load_image(name, root), labels[name]) for name in labels},
        split["same_field_groups"],
        count,
    )
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copy(root / "images" / f"{name}.jpg", out)
        shutil.copy(root / "annotations" / f"{name}.xml", out)
    return names


if __name__ == "__main__":
    print(*write_samples(), sep="\n")
