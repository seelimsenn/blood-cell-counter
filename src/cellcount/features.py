"""Describe each candidate in numbers the classifier can learn from.

Everything is measured along the 48 rays of the candidate and then summarised over the rays, so
the numbers stay the same when the photo is turned. Lengths are in working pixels and stain is
relative to a typical red cell (see `stain`), so size and lighting of the photo cancel out too.
"""

import numpy as np

from cellcount.candidates import DIRECTIONS, EMPTY, Candidates, sample_star
from cellcount.stain import Stain

DEPTHS = np.array([0, 0.2, 0.4, 0.6, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5], np.float32)
"""Where to look on a ray: 0 is the centre, 1 the outline, more than 1 the surroundings."""


def describe(candidates: Candidates, stain: Stain) -> dict[str, np.ndarray]:
    features = _stain_profiles(candidates, stain)
    features |= _edges(candidates, stain.dye)
    features |= _shape(candidates, stain.dye.shape)
    features["votes"] = candidates.votes
    return features


def _stain_profiles(candidates: Candidates, stain: Stain) -> dict[str, np.ndarray]:
    """Average stain from the centre outwards, and how much it differs between directions."""
    features = {}
    for channel, image in (("dye", stain.dye), ("purple", stain.purple)):
        values, inside = _sample(candidates, image, DEPTHS)
        mean = _mean(values, inside)
        spread = np.sqrt(np.maximum(_mean(values**2, inside) - mean**2, 0))
        for k, depth in enumerate(DEPTHS):
            features[f"{channel}_{depth:.2g}"] = mean[:, k]
            if depth > 0:
                features[f"{channel}_spread_{depth:.2g}"] = spread[:, k]
        if channel == "dye":
            empty = _mean(values < EMPTY, inside)
            features["background_within"] = empty[:, DEPTHS == np.float32(0.9)][:, 0]
            features["background_around"] = empty[:, DEPTHS == np.float32(1.25)][:, 0]
    return features


def _edges(candidates: Candidates, dye: np.ndarray) -> dict[str, np.ndarray]:
    """How well the outline sits on a real edge, where the stain drops from inside to outside."""
    x, y, reach = candidates.x, candidates.y, candidates.reach[:, :, None]
    values, _ = sample_star(dye, x, y, reach + np.array([-1.5, 0, 1.5], np.float32))
    _, inside = sample_star(dye, x, y, reach)
    drop, visible = (values[:, :, 0] - values[:, :, 2]) / 3, inside[:, :, 0]
    features = {
        f"edge_{name}": _quantile(drop, visible, share)
        for name, share in (("p10", 0.1), ("p25", 0.25), ("median", 0.5), ("p75", 0.75))
    }
    features["edge_mean"] = _mean(drop, visible)
    features["edge_share"] = _mean(drop > 0.037, visible)
    return features


def _shape(candidates: Candidates, shape: tuple[int, int]) -> dict[str, np.ndarray]:
    """Size, and how far the outline is from a circle.

    The Fourier transform of the distances splits the outline into simple parts: wave 1 is an
    off-centre circle, wave 2 an ellipse, wave 3 a triangle.
    """
    reach = candidates.reach
    waves = np.abs(np.fft.rfft(reach, axis=1)) / DIRECTIONS
    radius = waves[:, 0]
    boxes = candidates.boxes(shape[1], shape[0])
    points = candidates.outlines()
    outside = ((points < 0) | (points > (shape[1] - 1, shape[0] - 1))).any(axis=2)
    return {
        "radius": radius,
        "off_centre": 2 * waves[:, 1] / radius,
        "elongation": 2 * waves[:, 2] / radius,
        "triangularity": 2 * waves[:, 3] / radius,
        "fourth_wave": 2 * waves[:, 4] / radius,
        "roughness": np.abs(np.diff(reach, axis=1)).mean(axis=1),
        "visible_width": boxes[:, 2] - boxes[:, 0],
        "visible_height": boxes[:, 3] - boxes[:, 1],
        "outside": outside.mean(axis=1),
    }


def _sample(candidates: Candidates, image: np.ndarray, depths: np.ndarray):
    distances = candidates.reach[:, :, None] * depths
    return sample_star(image, candidates.x, candidates.y, distances)


def _mean(values: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Mean over the rays, counting only what lies inside the image; NaN if nothing does."""
    count = valid.sum(axis=1)
    return np.where(count > 0, (values * valid).sum(axis=1) / np.maximum(count, 1), np.nan)


def _quantile(values: np.ndarray, valid: np.ndarray, share: float) -> np.ndarray:
    ordered = np.sort(np.where(valid, values, np.inf), axis=1)
    count = valid.sum(axis=1)
    position = np.rint(share * np.maximum(count - 1, 0)).astype(int)
    return np.where(count > 0, ordered[np.arange(len(values)), position], np.nan)
