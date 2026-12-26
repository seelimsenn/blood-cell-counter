"""Propose places and outlines that could be a cell. Generous on purpose: the classifier decides.

Every candidate is a centre plus the distance to its outline in 48 directions. The image must be
scaled so that a red cell has WORKING_RADIUS; all lengths here are pixels of that small image.
"""

from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage
from skimage.segmentation import watershed

from cellcount.stain import Stain

WORKING_RADIUS = 26
"""Half the size of BCCD: enough detail for the outlines at a quarter of the pixels."""

DIRECTIONS = 48
ANGLES = 2 * np.pi * np.arange(DIRECTIONS) / DIRECTIONS
RAYS = np.stack([np.cos(ANGLES), np.sin(ANGLES)], axis=1).astype(np.float32)

EMPTY = 0.3
"""Below this share of the stain of a typical red cell a pixel is background."""

REMAP_ROWS = 32_000
"""cv2.remap takes fewer than 32767 rows, and a photo full of dots has more candidates."""


@dataclass(frozen=True, slots=True)
class Candidates:
    x: np.ndarray
    y: np.ndarray
    reach: np.ndarray
    """Distance from the centre to the outline: one row per candidate, one column per direction."""
    votes: np.ndarray
    """How strongly the edges around pointed at this centre. 0 for white cell candidates."""

    def outlines(self) -> np.ndarray:
        """Corner points, candidates x directions x 2. May lie outside the image."""
        centres = np.stack([self.x, self.y], axis=1)
        return centres[:, None, :] + self.reach[:, :, None] * RAYS

    def boxes(self, width: float, height: float) -> np.ndarray:
        """x1, y1, x2, y2 of the part of each outline that is inside the image."""
        points = np.clip(self.outlines(), 0, (width, height))
        return np.concatenate([points.min(axis=1), points.max(axis=1)], axis=1)


def find_candidates(stain: Stain) -> Candidates:
    x, y, votes = vote_for_centres(stain.dye)
    parts = [
        Candidates(x, y, trace_outlines(stain.dye, x, y, shortest, longest), votes)
        # Three guesses of the size, because the strongest edge may belong to a neighbour,
        # to the pale centre of the cell or to a pair of cells.
        for shortest, longest in ((13, 26), (18, 31), (23, 42))
    ]
    parts.append(purple_regions(stain.purple))
    return Candidates(
        *(np.concatenate([getattr(p, name) for p in parts]) for name in Candidates.__slots__)
    )


# --- red cells: where are the centres? ---


def edge_points(dye: np.ndarray, faintest: float) -> tuple[np.ndarray, ...]:
    """Position, inward direction and strength of every pixel on an edge."""
    dx = cv2.Sobel(dye, cv2.CV_32F, 1, 0, scale=1 / 8, borderType=cv2.BORDER_REPLICATE)
    dy = cv2.Sobel(dye, cv2.CV_32F, 0, 1, scale=1 / 8, borderType=cv2.BORDER_REPLICATE)
    strength = np.hypot(dx, dy)
    y, x = np.nonzero(strength > faintest)
    strength = strength[y, x]
    return x, y, dx[y, x] / strength, dy[y, x] / strength, strength


def cast_votes(edges: tuple[np.ndarray, ...], radius: float, shape: tuple[int, int], margin: int):
    """Every edge pixel votes for the point `radius` further into the cell it borders on."""
    x, y, inward_x, inward_y, weight = edges
    height, width = shape[0] + 2 * margin, shape[1] + 2 * margin
    to_x = np.rint(x + radius * inward_x).astype(int) + margin
    to_y = np.rint(y + radius * inward_y).astype(int) + margin
    valid = (to_x >= 0) & (to_x < width) & (to_y >= 0) & (to_y < height)
    flat = np.bincount(
        to_y[valid] * width + to_x[valid], weight[valid] / radius, minlength=height * width
    )
    return flat.reshape(height, width).astype(np.float32)


def local_peaks(surface: np.ndarray, distance: int, lowest: float):
    """x and y of pixels that are the highest within `distance`."""
    window = np.ones((2 * distance + 1, 2 * distance + 1), np.uint8)
    y, x = np.nonzero((surface == cv2.dilate(surface, window)) & (surface > lowest))
    return x, y


def vote_surface(dye: np.ndarray) -> np.ndarray:
    """A circular Hough transform that uses the direction of the edges.

    Stain falls from inside to outside, so the gradient on the rim of a cell points at its
    centre. Votes from one cell pile up there even when neighbours hide part of the rim. The
    margin of WORKING_RADIUS on every side lets cells that are cut by the image border have
    their centre outside.
    """
    margin = WORKING_RADIUS
    *position, strength = edge_points(dye, faintest=0.045)
    edges = (*position, np.sqrt(np.minimum(strength, 0.22)))
    votes = sum(
        cast_votes(edges, radius, dye.shape, margin)
        for radius in np.arange(0.6 * WORKING_RADIUS, 1.35 * WORKING_RADIUS)
    )
    return cv2.GaussianBlur(votes, (0, 0), 2)


def vote_for_centres(dye: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where the votes pile up: x, y and height of every peak."""
    margin = WORKING_RADIUS
    votes = vote_surface(dye)
    x, y = local_peaks(votes, distance=5, lowest=0.12)
    return (x - margin).astype(np.float32), (y - margin).astype(np.float32), votes[y, x]


# --- red cells: where is the outline? ---


def sample_star(image: np.ndarray, x: np.ndarray, y: np.ndarray, distances: np.ndarray):
    """Read the image along the 48 rays from every centre.

    `distances` is (steps,) or, when each ray has its own, (candidates, 48, steps).
    Returns the values and where they lie inside the image, both (candidates, 48, steps).
    """
    distances = np.broadcast_to(distances, (len(x), DIRECTIONS, distances.shape[-1]))
    to_x = (x[:, None, None] + distances * RAYS[:, :1]).astype(np.float32)
    to_y = (y[:, None, None] + distances * RAYS[:, 1:]).astype(np.float32)
    if len(x) == 0:
        return np.zeros(distances.shape, np.float32), np.zeros(distances.shape, bool)
    flat = len(x), -1
    map_x, map_y = to_x.reshape(flat), to_y.reshape(flat)
    values = np.concatenate(
        [
            cv2.remap(
                image,
                map_x[start : start + REMAP_ROWS],
                map_y[start : start + REMAP_ROWS],
                cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REPLICATE,
            )
            for start in range(0, len(x), REMAP_ROWS)
        ]
    )
    height, width = image.shape
    inside = (to_x >= 0) & (to_x <= width - 1) & (to_y >= 0) & (to_y <= height - 1)
    return values.reshape(distances.shape), inside


def trace_outlines(dye: np.ndarray, x: np.ndarray, y: np.ndarray, shortest: int, longest: int):
    """Find the closed outline that follows the best edge all around each centre.

    Seen from the centre, the outline is one distance per direction. Good distances are those
    where the stain drops; enclosing background is penalised; and the distance may change only
    slowly from one direction to the next, which carries the outline across hidden stretches.
    """
    distances = np.arange(shortest, longest, dtype=np.float32)
    before, _ = sample_star(dye, x, y, distances - 1.5)
    after, _ = sample_star(dye, x, y, distances + 1.5)
    drop = np.clip((before - after) / 3 / 0.185, 0, 1)

    here, inside = sample_star(dye, x, y, distances)
    background_enclosed = np.cumsum((here < EMPTY) & inside, axis=2)
    middle, half = (shortest + longest) / 2, (longest - shortest) / 2
    unusual_size = ((distances - middle) / half) ** 2

    cost = -drop + 0.1 * background_enclosed + 0.1 * unusual_size
    return distances[_cheapest_loop(cost.astype(np.float32))]


def _cheapest_loop(cost: np.ndarray, max_step: int = 2, step_cost: float = 0.15) -> np.ndarray:
    """Cheapest path once around, as an index per direction (dynamic programming).

    cost is (candidates, directions, distances). The path is followed for two turns and read
    from the middle, where it no longer depends on where it started.
    """
    candidates, directions, distances = cost.shape
    steps = np.arange(-max_step, max_step + 1)
    wall = np.full((candidates, max_step), np.inf, np.float32)
    total = np.zeros((candidates, distances), np.float32)
    came_from = np.empty((2 * directions, candidates, distances), np.int8)
    for turn in range(2 * directions):
        padded = np.concatenate([wall, total, wall], axis=1)
        options = np.stack(
            [
                padded[:, max_step + step : max_step + step + distances] + step_cost * step**2
                for step in steps
            ]
        )
        choice = options.argmin(axis=0)
        came_from[turn] = steps[choice]
        total = np.take_along_axis(options, choice[None], 0)[0] + cost[:, turn % directions]

    path = np.empty((candidates, 2 * directions), np.int64)
    at, every = total.argmin(axis=1), np.arange(candidates)
    for turn in reversed(range(2 * directions)):
        path[:, turn] = at
        at = at + came_from[turn, every, at]
    half = directions // 2
    return np.concatenate([path[:, directions : directions + half], path[:, half:directions]], 1)


# --- white cells ---


def purple_regions(purple: np.ndarray) -> Candidates:
    """White cells are purple all over, so their region is found by colour alone.

    Two thresholds: the lower one includes faint cytoplasm, the higher one keeps the cell apart
    from purplish rims of red cells. Where a region has several thick parts it may be several
    white cells that touch, so the parts are proposed as well.
    """
    found = []
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    for threshold in (0.3, 0.44):
        mask = np.pad((purple > threshold).astype(np.uint8), 20, mode="edge")
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, disc)[20:-20, 20:-20]
        mask = ndimage.binary_fill_holes(mask).astype(np.uint8)
        regions, count = ndimage.label(mask)
        found += _outline_regions(regions)

        thickness = cv2.distanceTransform(np.pad(mask, 1, mode="edge"), cv2.DIST_L2, 5)[1:-1, 1:-1]
        thickness = cv2.GaussianBlur(thickness, (0, 0), 3)
        x, y = local_peaks(thickness, distance=12, lowest=8)
        if len(x) > count:
            seeds = np.zeros(mask.shape, int)
            seeds[y, x] = np.arange(1, len(x) + 1)
            found += _outline_regions(watershed(-thickness, seeds, mask=mask))

    x, y = np.array([centre for centre, _ in found], np.float32).reshape(-1, 2).T
    reach = np.array([reach for _, reach in found], np.float32).reshape(-1, DIRECTIONS)
    return Candidates(x, y, reach, np.zeros(len(x), np.float32))


def _outline_regions(regions: np.ndarray) -> list[tuple[tuple[float, float], np.ndarray]]:
    """Centre of mass and distance to the farthest pixel in each direction, per region."""
    smallest = 300  # pixels; a platelet covers about 250, a red cell about 1800
    steps = np.arange(5 * WORKING_RADIUS)  # white cells reach 2.5 radii, 5 is on the safe side
    found = []
    for number in range(1, regions.max() + 1):
        region = regions == number
        if region.sum() < smallest:
            continue
        y, x = ndimage.center_of_mass(region)
        on_ray, inside = sample_star(region.astype(np.float32), np.array([x]), np.array([y]), steps)
        belongs = (on_ray[0] > 0.5) & inside[0]
        reach = np.where(belongs, steps, 0).max(axis=1) + 0.5
        # The median over 5 directions removes spikes where a neighbour touches the region.
        found.append(((x, y), ndimage.median_filter(reach, 5, mode="wrap")))
    return found
