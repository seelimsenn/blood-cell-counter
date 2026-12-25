"""Divide the images into train, validation and test without letting the parts share a field.

BCCD contains photos of the same patch of blood taken twice with the microscope stage moved a
little. Such a pair looks different pixel by pixel but shows the same cells, so putting one half
in train and the other in test would let the classifier meet its exam questions in advance.
"""

import json
import random
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from scipy import fft

from cellcount.dataset import image_ids, load_image
from cellcount.paths import SPLIT_FILE

SEED = 42
FRACTIONS = {"train": 0.6, "val": 0.2, "test": 0.2}

WIDTH, HEIGHT = 160, 120
MIN_SHARED_AREA = 0.12
SAME_FIELD = 0.8
"""Real pairs correlate at 0.86 or more once aligned, unrelated ones stay below 0.73."""
PEAKS = 8
"""Shifts to try per pair. The strongest peak alone misses pairs that share only a corner."""


def _thumbnail(image: np.ndarray) -> np.ndarray:
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    small = cv2.resize(grey, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA).astype(np.float32)
    return small - small.mean()


def _agreement(a: np.ndarray, b: np.ndarray, dy: int, dx: int) -> float:
    """Correlation of the area two thumbnails share after moving `b` by (dy, dx)."""
    a = a[max(0, dy) : HEIGHT + min(0, dy), max(0, dx) : WIDTH + min(0, dx)]
    b = b[max(0, -dy) : HEIGHT + min(0, -dy), max(0, -dx) : WIDTH + min(0, -dx)]
    if a.size < MIN_SHARED_AREA * WIDTH * HEIGHT:
        return 0.0
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-9))


def _signed(peak: int) -> tuple[int, int]:
    """Position in the correlation surface to a shift that may be negative."""
    dy, dx = divmod(peak, 2 * WIDTH)
    return dy - 2 * HEIGHT * (dy >= HEIGHT), dx - 2 * WIDTH * (dx >= WIDTH)


def overlapping_pairs(images: Mapping[str, np.ndarray]) -> list[tuple[str, str, float]]:
    """Find photos of the same field by phase correlation: which shift lines two images up?"""
    names = sorted(images)
    small = np.stack([_thumbnail(images[n]) for n in names])
    padded = (2 * HEIGHT, 2 * WIDTH)
    spectra = fft.rfft2(small, padded)

    def matches_after(i: int) -> list[tuple[str, str, float]]:
        cross = spectra[i] * np.conj(spectra[i + 1 :])
        size = np.abs(cross)
        cross /= size + 1e-3 * size.mean()
        surface = fft.irfft2(cross, padded).reshape(len(cross), -1)
        peaks = np.argpartition(-surface, PEAKS, axis=1)[:, :PEAKS]
        found = []
        for j, candidates in enumerate(peaks, start=i + 1):
            best = max(_agreement(small[i], small[j], *_signed(int(p))) for p in candidates)
            if best >= SAME_FIELD:
                found.append((names[i], names[j], round(best, 3)))
        return found

    with ThreadPoolExecutor(max_workers=4) as pool:
        return [pair for found in pool.map(matches_after, range(len(names) - 1)) for pair in found]


def group_overlapping(images: Mapping[str, np.ndarray]) -> list[list[str]]:
    """Every image in exactly one group; images that share a field share a group."""
    group_of = {name: {name} for name in images}
    for a, b, _ in overlapping_pairs(images):
        merged = group_of[a] | group_of[b]
        for name in merged:
            group_of[name] = merged
    return sorted(list(group) for group in {tuple(sorted(g)) for g in group_of.values()})


def assign(groups: Sequence[Sequence[str]], seed: int = SEED) -> dict[str, list[str]]:
    """Shuffle the groups and fill test, then validation, then train."""
    order = sorted(list(g) for g in groups)
    random.Random(seed).shuffle(order)
    total = sum(len(g) for g in order)
    parts: dict[str, list[str]] = {part: [] for part in FRACTIONS}
    for group in order:
        part = next(
            (p for p in ("test", "val") if len(parts[p]) < round(FRACTIONS[p] * total)), "train"
        )
        parts[part].extend(group)
    return {part: sorted(names) for part, names in parts.items()}


def make_split() -> dict:
    images = {name: load_image(name) for name in image_ids()}
    groups = group_overlapping(images)
    return {
        "seed": SEED,
        "same_field_groups": [g for g in groups if len(g) > 1],
        "parts": assign(groups),
    }


def write_split() -> dict:
    split = make_split()
    SPLIT_FILE.parent.mkdir(exist_ok=True)
    SPLIT_FILE.write_text(json.dumps(split, indent=1) + "\n")
    return split
