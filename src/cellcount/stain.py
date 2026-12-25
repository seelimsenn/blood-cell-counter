"""Turn colours into amounts of stain, so that the lamp and the camera stop mattering.

Stain absorbs light in proportion: a pixel keeps the share exp(-stain) of the light of the empty
background. Taking the logarithm of that share gives a scale on which background is 0 and two
overlapping cells add up, whatever the brightness or tint of the photo.
"""

from dataclasses import dataclass

import cv2
import numpy as np

BACKGROUND_PERCENTILE = 92
"""The brightest 8 % of the pixels are taken as background. Crowded photos leave little more."""
FAINTEST_CONTRAST = 0.1
"""A red cell absorbs 0.2 to 0.6. Below this there is no cell, only noise to be kept small."""


@dataclass(frozen=True, slots=True)
class Stain:
    """Stain per pixel. Background is 0, and a typical red cell is 1 in `dye`."""

    dye: np.ndarray
    """Absorbed green light: every kind of cell shows up."""
    purple: np.ndarray
    """Absorbed green minus absorbed blue. Haemoglobin takes both, so red cells cancel out and
    only what is purple remains: white cells and platelets."""


def measure_stain(image_bgr: np.ndarray) -> Stain:
    """Expects an image in which a red cell has the working size (see `candidates`)."""
    smooth = cv2.GaussianBlur(image_bgr, (0, 0), 1.5).reshape(-1, 3).astype(np.float32)
    green = smooth[:, 1]
    background = np.median(smooth[green >= np.percentile(green, BACKGROUND_PERCENTILE)], axis=0)

    light = np.maximum(cv2.GaussianBlur(image_bgr, (0, 0), 1.0).astype(np.float32), 1)
    absorbed = np.log(np.maximum(background, 1) / light)
    absorbed /= _contrast(absorbed[..., 1])
    blue, green = absorbed[..., 0], absorbed[..., 1]
    return Stain(dye=green, purple=cv2.GaussianBlur(green - blue, (0, 0), 1.5))


def _contrast(green: np.ndarray) -> float:
    """How much green light a typical cell absorbs: the median of what Otsu calls stained."""
    limited = np.clip(green / 0.6, 0, 1)  # so that a dark nucleus cannot pull the threshold up
    as_bytes = (255 * limited).astype(np.uint8)
    _, stained = cv2.threshold(as_bytes, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if not stained.any():
        return FAINTEST_CONTRAST
    return max(float(np.median(green[stained > 0])), FAINTEST_CONTRAST)
