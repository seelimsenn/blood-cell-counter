"""Download and read the BCCD blood smear images and their labels."""

import hashlib
import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from cellcount.paths import DATA, SPLIT_FILE
from cellcount.types import Box, box_area, iou

COMMIT = "d272fb14cdff6e473fafeeeba32aba5f560e9e43"
URL = f"https://codeload.github.com/Shenggan/BCCD_Dataset/zip/{COMMIT}"
CONTENT_DIGEST = "bd1c0f0fd7b596e2771fcf2b1ea6ab5efc827c6b41ab5a1c36da5688520bd853"

WANTED = re.compile(
    r"[^/]+/(?:BCCD/(JPEGImages|Annotations|ImageSets/Main)/([\w-]+\.(?:jpg|xml|txt))|(LICENSE))$"
)
FOLDERS = {"JPEGImages": "images", "Annotations": "annotations", "ImageSets/Main": "lists"}

SAME_CELL_IOU = 0.9
"""Two boxes of one kind that overlap this much are one cell that was labelled twice."""


@dataclass(frozen=True, slots=True)
class Labels:
    rbc: tuple[Box, ...]
    wbc: tuple[Box, ...]
    platelets: tuple[Box, ...] = ()


def clean_boxes(boxes: Iterable[Box]) -> tuple[Box, ...]:
    kept: list[Box] = []
    for box in boxes:
        if box_area(box) > 0 and all(iou(box, other) < SAME_CELL_IOU for other in kept):
            kept.append(box)
    return tuple(kept)


def raw_boxes(xml: str) -> dict[str, list[Box]]:
    """Boxes exactly as the annotators left them, by label name."""
    boxes: dict[str, list[Box]] = {"RBC": [], "WBC": [], "Platelets": []}
    for item in ET.fromstring(xml).iter("object"):
        corners = tuple(
            int(item.findtext(f"bndbox/{side}")) for side in ("xmin", "ymin", "xmax", "ymax")
        )
        boxes[item.findtext("name")].append(corners)
    return boxes


def parse_annotation(xml: str) -> Labels:
    boxes = raw_boxes(xml)
    return Labels(
        rbc=clean_boxes(boxes["RBC"]),
        wbc=clean_boxes(boxes["WBC"]),
        platelets=clean_boxes(boxes["Platelets"]),
    )


def extract_archive(raw: bytes, target: Path, expected_digest: str | None) -> None:
    """Unpack the parts of the archive this project uses, after checking nothing changed.

    The digest covers file names and contents rather than the zip itself, because GitHub
    may compress the same files differently from one day to the next.
    """
    files: dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name in archive.namelist():
            if match := WANTED.match(name):
                folder, file_name, licence = match.groups()
                files[licence or f"{FOLDERS[folder]}/{file_name}"] = archive.read(name)

    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode() + b"\0" + hashlib.sha256(files[name]).digest())
    if expected_digest is not None and digest.hexdigest() != expected_digest:
        raise ValueError(
            f"The downloaded dataset does not match the version this project was built on "
            f"(got {digest.hexdigest()}, expected {expected_digest})."
        )

    for name, content in files.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def download(target: Path = DATA) -> None:
    with urllib.request.urlopen(URL, timeout=60) as response:
        extract_archive(response.read(), target, CONTENT_DIGEST)


def image_ids(root: Path = DATA) -> list[str]:
    names = sorted(p.stem for p in (root / "images").glob("*.jpg"))
    if not names:
        raise FileNotFoundError(
            f"No images in {root / 'images'}. Run `uv run cellcount download` first."
        )
    return names


def load_image(name: str, root: Path = DATA) -> np.ndarray:
    """The image as OpenCV likes it: height x width x 3, blue first."""
    image = cv2.imread(str(root / "images" / f"{name}.jpg"), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(root / "images" / f"{name}.jpg")
    return image


def load_labels(name: str, root: Path = DATA) -> Labels:
    return parse_annotation((root / "annotations" / f"{name}.xml").read_text())


def split_ids(part: str) -> list[str]:
    """Image names of "train", "val" or "test"."""
    return json.loads(SPLIT_FILE.read_text())["parts"][part]
