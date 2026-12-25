import cv2
import numpy as np
import pytest

from cellcount import baseline
from cellcount.baseline import count_cells

BACKGROUND = (225, 225, 225)
RED_CELL = (150, 140, 190)
NUCLEUS = (130, 40, 80)


def smear(size=(331, 504)) -> np.ndarray:
    return np.full((*size, 3), BACKGROUND, np.uint8)


def draw_cell(image, center, radius, colour=RED_CELL) -> None:
    cv2.circle(image, center, radius, colour, -1, cv2.LINE_AA)


def centre(detection) -> tuple[float, float]:
    x1, y1, x2, y2 = detection.box
    return (x1 + x2) / 2, (y1 + y2) / 2


def test_counts_separate_red_and_white_cells():
    image = smear()
    for center in [(60, 60), (160, 80), (260, 60), (100, 200)]:
        draw_cell(image, center, 17)
    draw_cell(image, (380, 200), 36, NUCLEUS)

    result = count_cells(image, variant="fixed")

    assert (result.count("rbc"), result.count("wbc")) == (4, 1)


def test_original_loses_a_white_cell_that_the_fix_finds():
    """Light specks in the nucleus survive when the opening is thrown away, so the share of
    light pixels passes the limit and the white cell is counted as a red one."""
    image = smear()
    draw_cell(image, (250, 160), 30, NUCLEUS)
    for y in range(146, 176, 4):
        for x in range(236, 266, 4):
            image[y : y + 2, x : x + 2] = 215

    original = count_cells(image, variant="original")
    fixed = count_cells(image, variant="fixed")

    assert (original.count("rbc"), original.count("wbc")) == (1, 0)
    assert (fixed.count("rbc"), fixed.count("wbc")) == (0, 1)


def test_rescaled_finds_cells_the_fixed_radius_range_cannot_reach():
    image = smear((480, 640))
    centers = [(120, 120), (330, 130), (520, 340)]
    for center in centers:
        draw_cell(image, center, 52)

    result = count_cells(image, cell_radius=52, variant="rescaled")

    assert result.count("rbc") == 3
    for x, y in centers:
        assert any(np.hypot(cx - x, cy - y) < 6 for cx, cy in map(centre, result.detections))
    widths = [d.box[2] - d.box[0] for d in result.detections]
    assert widths == pytest.approx([104] * 3, abs=16)


def test_boxes_and_outlines_stay_inside_the_image():
    image = smear()
    draw_cell(image, (8, 100), 17)
    draw_cell(image, (250, 325), 17)

    result = count_cells(image, variant="fixed")

    assert result.count("rbc") == 2
    for detection in result.detections:
        x1, y1, x2, y2 = detection.box
        assert 0 <= x1 < x2 <= 504 and 0 <= y1 < y2 <= 331
        assert all(0 <= x <= 504 and 0 <= y <= 331 for x, y in detection.outline)


def test_dropped_circles_are_reported_as_rejected():
    image = smear()
    draw_cell(image, (250, 160), 40, NUCLEUS)
    cv2.circle(image, (100, 100), 17, (120, 120, 120), 1, cv2.LINE_AA)  # a ring of background

    result = count_cells(image, variant="fixed")

    assert result.count("rbc") == 0
    assert any(np.hypot(x - 100, y - 100) < 5 for x, y in map(centre, result.rejected))


@pytest.mark.parametrize("variant", ["original", "fixed", "rescaled"])
@pytest.mark.parametrize("shape", [(20, 20), (480, 640), (1, 300)])
def test_blank_images_have_no_cells(variant, shape):
    assert count_cells(smear(shape), variant=variant).detections == ()


def test_unknown_variant_is_an_error():
    with pytest.raises(ValueError, match="variant"):
        count_cells(smear(), variant="best")


def test_rescaling_never_blows_the_image_up_beyond_the_limit(monkeypatch):
    seen = []

    def remember(image, open_first):
        seen.append(image.shape)
        return [], [], []

    monkeypatch.setattr(baseline, "_find", remember)
    baseline.count_cells(np.full((300, 400, 3), 200, np.uint8), cell_radius=2)

    assert max(seen[0][:2]) == baseline.LARGEST_SIDE


def test_the_tuned_radius_decides_how_far_the_image_is_shrunk(monkeypatch):
    seen = []

    def remember(image, open_first):
        seen.append(image.shape[:2])
        return [], [], []

    monkeypatch.setattr(baseline, "_find", remember)
    photo = np.full((300, 400, 3), 200, np.uint8)
    baseline.count_cells(photo, cell_radius=40, tuned_radius=20)

    assert seen == [(150, 200)]
