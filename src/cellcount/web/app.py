"""The local web interface: a static page and the few endpoints it talks to.

Errors leave as {"error": code}. The page owns the wording, because it speaks two languages.
"""

import io
import json
import threading
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Annotated

import cv2
import numpy as np
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from starlette.datastructures import FormData, UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from cellcount import baseline, improved
from cellcount.dataset import Labels, parse_annotation
from cellcount.paths import RESULTS, SAMPLES
from cellcount.scale import BCCD_CELL_RADIUS, estimate_cell_radius
from cellcount.types import CountResult, Detection

STATIC = Path(__file__).parent / "static"

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_BODY_BYTES = MAX_FILE_BYTES + 16 * 1024
"""The form around the file needs a little room of its own."""
MAX_PIXELS = 40_000_000
MIN_CELL_RADIUS = 2
COUNTED_AT_ONCE = 2
"""One count of a large photo can take more than a gigabyte of memory."""
COUNTING = threading.BoundedSemaphore(COUNTED_AT_ONCE)
FORMATS = ("JPEG", "PNG", "WEBP")

MIN_GROUND_LUMINANCE = 0.45
"""Light enough for ink (8:1) and for the blue of the white cells (4.5:1)."""

HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self' blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    # The files change while the project is being worked on, so the browser should always ask.
    "Cache-Control": "no-cache",
}

# FastAPI's own documentation pages load scripts from another server, so they stay off.
app = FastAPI(title="Blood cell counter", docs_url=None, redoc_url=None, openapi_url=None)


class Refused(Exception):
    """A request we understood and will not carry out."""

    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


@app.exception_handler(Refused)
async def explain_refusal(request: Request, refused: Refused) -> JSONResponse:
    return JSONResponse({"error": refused.code}, refused.status)


@app.middleware("http")
async def refuse_other_sites(request: Request, call_next):
    """A page from elsewhere could post photos to us. Browsers say where a request comes from."""
    origin = request.headers.get("origin")
    if origin is not None and origin != f"{request.url.scheme}://{request.headers.get('host')}":
        return JSONResponse({"error": "foreign_origin"}, 403)
    return await call_next(request)


@app.middleware("http")
async def add_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.update(HEADERS)
    return response


# Another site can make its own host name resolve to 127.0.0.1 (DNS rebinding).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


# --- Samples and results -------------------------------------------------------------------


def _sample_ids() -> list[str]:
    return sorted(path.stem for path in SAMPLES.glob("*.jpg"))


def _sample_labels(name: str) -> Labels:
    return parse_annotation((SAMPLES / f"{name}.xml").read_text())


def _label_counts(labels: Labels) -> dict[str, int]:
    return {"rbc": len(labels.rbc), "wbc": len(labels.wbc)}


def _sample_path(name: str) -> Path:
    """Only names we listed ourselves become paths, so a request cannot leave the folder."""
    if name not in _sample_ids():
        raise Refused(404, "unknown_sample")
    return SAMPLES / f"{name}.jpg"


@app.get("/api/samples")
def samples() -> list[dict]:
    listed = []
    for name in _sample_ids():
        with Image.open(SAMPLES / f"{name}.jpg") as image:
            width, height = image.size
        labels = _label_counts(_sample_labels(name))
        listed.append({"id": name, "width": width, "height": height, "labels": labels})
    return listed


@app.get("/api/samples/{name}.jpg")
def sample_image(name: str) -> FileResponse:
    return FileResponse(_sample_path(name), media_type="image/jpeg")


@app.get("/api/results")
def results() -> dict:
    path = RESULTS / "test.json"
    if not path.exists():
        raise Refused(404, "no_results")
    return json.loads(path.read_text())


# --- Reading a photo -----------------------------------------------------------------------


class InMemoryParser(MultiPartParser):
    # By default files over 1 MB go to a temporary file. A visitor's photo should not.
    spool_max_size = MAX_BODY_BYTES


async def _limited(chunks: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    """Pass the body on, and give up as soon as it is too long."""
    size = 0
    async for chunk in chunks:
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            raise Refused(413, "too_large")
        yield chunk


async def read_form(request: Request) -> AsyncIterator[FormData]:
    if not request.headers.get("content-type", "").startswith("multipart/form-data"):
        raise Refused(422, "no_photo")
    try:
        form = await InMemoryParser(request.headers, _limited(request.stream())).parse()
    except MultiPartException as error:
        raise Refused(422, "no_photo") from error
    try:
        yield form
    finally:
        await form.close()


def _decode(content: bytes) -> np.ndarray:
    if len(content) > MAX_FILE_BYTES:
        raise Refused(413, "too_large")
    try:
        # Pillow reads the size from the header, before any pixel takes up memory.
        with Image.open(io.BytesIO(content), formats=FORMATS) as header:
            width, height = header.size
    except (UnidentifiedImageError, OSError, SyntaxError) as error:
        raise Refused(415, "not_an_image") from error
    except Image.DecompressionBombError as error:
        raise Refused(413, "too_many_pixels") from error
    if width * height > MAX_PIXELS:
        raise Refused(413, "too_many_pixels")
    # IMREAD_COLOR also turns the photo upright when the camera noted how it was held.
    image = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise Refused(415, "not_an_image")
    return image


def _given_cell_radius(form: FormData, image: np.ndarray) -> float | None:
    text = form.get("cell_radius")
    if text is None:
        return None
    try:
        radius = float(text)
    except (TypeError, ValueError):
        radius = 0.0
    # Written this way round, "nan" fails the test too.
    if not MIN_CELL_RADIUS <= radius <= max(image.shape[:2]):
        raise Refused(422, "bad_cell_radius")
    return radius


# --- Counting ------------------------------------------------------------------------------


def luminance(rgb) -> float:
    """Relative luminance as WCAG defines it: 0 for black, 1 for white."""
    channels = np.asarray(list(rgb)) / 255
    linear = np.where(channels <= 0.04045, channels / 12.92, ((channels + 0.055) / 1.055) ** 2.4)
    return float(linear @ (0.2126, 0.7152, 0.0722))


def ground_colour(image: np.ndarray) -> str:
    """The colour of the empty glass between the cells, which the page takes over."""
    small = cv2.resize(image, (160, 120), interpolation=cv2.INTER_AREA)
    green = small[..., 1]  # blood absorbs green, so cells and glass differ most here
    threshold, _ = cv2.threshold(green, 0, 255, cv2.THRESH_OTSU)
    glass = small[green > threshold] if green.max() > threshold else small.reshape(-1, 3)
    rgb = np.median(glass, axis=0)[::-1]
    while luminance(rgb) < MIN_GROUND_LUMINANCE:
        rgb = rgb + 0.05 * (255 - rgb)
    return "#" + "".join(f"{round(value):02x}" for value in rgb)


def _as_json(detection: Detection) -> dict:
    return {
        "kind": detection.kind,
        "box": [round(float(value), 1) for value in detection.box],
        "score": round(float(detection.score), 3),
        "outline": [[round(float(x), 1), round(float(y), 1)] for x, y in detection.outline],
    }


def _run(
    count_cells: Callable[[np.ndarray, float], CountResult], image: np.ndarray, cell_radius: float
) -> dict:
    start = time.perf_counter()
    result = count_cells(image, cell_radius)
    milliseconds = (time.perf_counter() - start) * 1000
    return {
        "ms": round(milliseconds, 1),
        "counts": {"rbc": result.count("rbc"), "wbc": result.count("wbc")},
        "detections": [_as_json(d) for d in result.detections],
        "rejected": [_as_json(d) for d in result.rejected],
    }


@app.post("/api/analyze")
def analyze(form: Annotated[FormData, Depends(read_form)]) -> dict:
    """Count one photo with both methods. A plain `def`, so FastAPI runs it in a thread."""
    with COUNTING:
        return _count_both(form)


def _count_both(form: FormData) -> dict:
    name, file = form.get("sample"), form.get("file")
    if isinstance(name, str):
        image = _decode(_sample_path(name).read_bytes())
        labels = _label_counts(_sample_labels(name))
    elif isinstance(file, UploadFile):
        image, labels = _decode(file.file.read()), None
    else:
        raise Refused(422, "no_photo")

    if (cell_radius := _given_cell_radius(form, image)) is not None:
        source = "manual"
    elif labels is not None:
        cell_radius, source = BCCD_CELL_RADIUS, "known"
    else:
        cell_radius, source = float(estimate_cell_radius(image)), "estimated"

    height, width = image.shape[:2]
    return {
        "width": width,
        "height": height,
        "cell_radius": round(cell_radius, 1),
        "cell_radius_source": source,
        "ground": ground_colour(image),
        "labels": labels,
        "methods": {
            # The rescaled variant is the hand-tuned method at its best on these photos.
            "baseline": _run(baseline.count_cells, image, cell_radius),
            "improved": _run(improved.count_cells, image, cell_radius),
        },
    }


app.mount("/", StaticFiles(directory=STATIC, html=True))
