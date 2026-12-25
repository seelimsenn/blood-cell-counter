"""Drawn blood smears: images whose true cell count is known because the test drew them."""

import cv2
import numpy as np

# Typical colours in BCCD (blue, green, red). White cells absorb green and red, but no blue.
BACKGROUND = (208, 212, 210)
RED_CELL = (155, 150, 180)
PALE_CENTRE = (180, 180, 200)
CYTOPLASM = (208, 165, 185)
NUCLEUS = (208, 112, 148)
RADIUS = 48
"""Radius of the drawn red cells: a label box around one would be about 105 px wide."""


def empty_smear(width: int = 640, height: int = 480) -> np.ndarray:
    """Background with a little camera noise, always the same."""
    noise = np.random.default_rng(0).normal(0, 2, (height, width, 1))
    return np.clip(np.array(BACKGROUND) + noise, 0, 255).astype(np.uint8)


def draw_red_cell(image: np.ndarray, x: int, y: int, radius: int = RADIUS) -> None:
    cell = image.copy()
    cv2.circle(cell, (x, y), radius, RED_CELL, -1, cv2.LINE_AA)
    cv2.circle(cell, (x, y), radius // 3, PALE_CENTRE, -1, cv2.LINE_AA)
    image[:] = cv2.GaussianBlur(cell, (0, 0), 2)


def draw_white_cell(image: np.ndarray, x: int, y: int, radius: int = 85) -> None:
    cell = image.copy()
    cv2.circle(cell, (x, y), radius, CYTOPLASM, -1, cv2.LINE_AA)
    for dx, dy in ((-0.35, -0.2), (0.25, -0.3), (0.05, 0.35)):
        lobe = round(x + dx * radius), round(y + dy * radius)
        cv2.circle(cell, lobe, round(0.38 * radius), NUCLEUS, -1, cv2.LINE_AA)
    image[:] = cv2.GaussianBlur(cell, (0, 0), 2)


def draw_platelet(image: np.ndarray, x: int, y: int) -> None:
    cell = image.copy()
    cv2.circle(cell, (x, y), 16, NUCLEUS, -1, cv2.LINE_AA)
    image[:] = cv2.GaussianBlur(cell, (0, 0), 3)
