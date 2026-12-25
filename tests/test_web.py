import io
import json
import re
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pytest
from PIL import Image

from cellcount.web import app as web

with warnings.catch_warnings():
    # Starlette announces that its test client will move from httpx to a successor.
    warnings.simplefilter("ignore")
    from fastapi.testclient import TestClient

GLASS = (198, 200, 196)
RED_CELL = (120, 130, 190)

XML = """<annotation><object><name>RBC</name>
<bndbox><xmin>50</xmin><ymin>50</ymin><xmax>150</xmax><ymax>150</ymax></bndbox></object>
</annotation>"""


def drawn_smear() -> np.ndarray:
    """Four red cells of the size BCCD has, on empty glass."""
    image = np.full((320, 420, 3), GLASS, np.uint8)
    for centre in ((100, 100), (300, 90), (110, 230), (310, 220)):
        cv2.circle(image, centre, 50, RED_CELL, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(image, (5, 5), 0)


def encoded(image: np.ndarray, extension: str = ".png") -> bytes:
    return cv2.imencode(extension, image)[1].tobytes()


@pytest.fixture
def client(tmp_path, monkeypatch):
    samples = tmp_path / "samples"
    samples.mkdir()
    (samples / "smear.jpg").write_bytes(encoded(drawn_smear(), ".jpg"))
    (samples / "smear.xml").write_text(XML)
    (tmp_path / "secret.jpg").write_bytes(b"not for the browser")
    monkeypatch.setattr(web, "SAMPLES", samples)
    monkeypatch.setattr(web, "RESULTS", tmp_path / "results")
    # The test client's own host name, "testserver", is not one the app answers to.
    return TestClient(web.app, base_url="http://127.0.0.1", raise_server_exceptions=False)


def analyze(client, content: bytes | None = None, **fields):
    files = {"file": ("photo.png", content, "image/png")} if content is not None else None
    # A form without a file would be sent as urlencoded, so the fields go in as parts too.
    parts = [(name, (None, str(value))) for name, value in fields.items()]
    return client.post("/api/analyze", files=[*parts, *(files or {}).items()])


def test_the_page_is_served_with_a_policy_that_allows_only_our_own_files(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    policy = response.headers["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "unsafe" not in policy and "http" not in policy
    assert response.headers["x-content-type-options"] == "nosniff"


def test_every_file_the_page_asks_for_is_there(client):
    asked, seen = ["index.html"], set()
    while asked:
        name = asked.pop()
        seen.add(name)
        response = client.get(f"/{name}")
        assert response.status_code == 200, name
        if name.endswith((".html", ".css", ".js")):
            wanted = re.findall(r'(?:src=|href=|url\(|from )"(?:\./)?([\w./-]+)"', response.text)
            asked += set(wanted) - seen
    assert {"main.js", "style.css", "fonts/archivo-latin-wdth-normal.woff2"} <= seen


def test_samples_are_listed_with_their_label_counts(client):
    assert client.get("/api/samples").json() == [
        {"id": "smear", "width": 420, "height": 320, "labels": {"rbc": 1, "wbc": 0}}
    ]
    assert client.get("/api/samples/smear.jpg").headers["content-type"] == "image/jpeg"


@pytest.mark.parametrize("name", ["nothing", "..%2Fsecret", "%2e%2e%2fsecret", "smear.xml%00"])
def test_only_listed_samples_can_be_read(client, name):
    response = client.get(f"/api/samples/{name}.jpg")
    assert response.status_code == 404
    assert b"not for the browser" not in response.content
    assert analyze(client, sample=name).status_code == 404


def test_analyzing_a_sample_returns_both_methods_and_the_labels(client):
    answer = analyze(client, sample="smear").json()
    assert (answer["width"], answer["height"]) == (420, 320)
    assert answer["cell_radius_source"] == "known"
    assert answer["labels"] == {"rbc": 1, "wbc": 0}
    assert set(answer["methods"]) == {"baseline", "improved"}
    old = answer["methods"]["baseline"]
    assert old["counts"]["rbc"] == sum(d["kind"] == "rbc" for d in old["detections"]) == 4
    assert old["ms"] > 0
    cell = old["detections"][0]
    assert len(cell["box"]) == 4 and len(cell["outline"]) > 8
    assert all(value == round(value, 1) for point in cell["outline"] for value in point)


def test_an_upload_has_no_labels_and_an_estimated_or_given_cell_size(client):
    photo = encoded(drawn_smear())
    estimated = analyze(client, photo).json()
    assert estimated["labels"] is None
    assert estimated["cell_radius_source"] == "estimated"
    given = analyze(client, photo, cell_radius=40).json()
    assert (given["cell_radius"], given["cell_radius_source"]) == (40, "manual")


def test_a_photo_taken_sideways_is_turned_upright(client):
    photo = Image.fromarray(drawn_smear()[..., ::-1])
    exif = photo.getexif()
    exif[0x0112] = 6  # "turn a quarter clockwise to view", as phones write it
    buffer = io.BytesIO()
    photo.save(buffer, "JPEG", exif=exif)
    answer = analyze(client, buffer.getvalue()).json()
    assert (answer["width"], answer["height"]) == (320, 420)


def test_the_ground_is_the_colour_of_the_empty_glass(client):
    ground = analyze(client, encoded(drawn_smear())).json()["ground"]
    red, green, blue = bytes.fromhex(ground[1:])
    assert np.abs(np.subtract((blue, green, red), GLASS)).max() <= 3


def test_the_ground_stays_light_enough_to_read_ink_on(client):
    ground = analyze(client, encoded(np.zeros((60, 80, 3), np.uint8))).json()["ground"]
    ink = web.luminance((0x1B, 0x14, 0x24))
    contrast = (web.luminance(bytes.fromhex(ground[1:])) + 0.05) / (ink + 0.05)
    assert contrast >= 7


@pytest.mark.parametrize(
    ("content", "status", "code"),
    [
        (b"", 415, "not_an_image"),
        (b"this is a text file", 415, "not_an_image"),
        (encoded(drawn_smear())[:400], 415, "not_an_image"),
        (encoded(drawn_smear(), ".bmp"), 415, "not_an_image"),
        (encoded(np.zeros((8000, 5001), np.uint8)), 413, "too_many_pixels"),
        (b"0" * (web.MAX_FILE_BYTES + 1), 413, "too_large"),
    ],
    ids=["empty", "text", "cut short", "other format", "too many pixels", "too large"],
)
def test_files_that_cannot_be_used_are_refused(client, content, status, code):
    response = analyze(client, content)
    assert (response.status_code, response.json()) == (status, {"error": code})


def test_a_large_body_is_refused_before_it_has_been_read(client):
    sent = 0

    def endless():
        nonlocal sent
        yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a"\r\n\r\n'
        while sent < 5 * web.MAX_FILE_BYTES:
            sent += 1 << 20
            yield bytes(1 << 20)

    response = client.post(
        "/api/analyze",
        content=endless(),
        headers={"content-type": "multipart/form-data; boundary=x"},
    )
    assert (response.status_code, response.json()) == (413, {"error": "too_large"})


def test_a_request_without_a_photo_is_refused(client):
    assert client.post("/api/analyze").json() == {"error": "no_photo"}
    assert analyze(client, cell_radius=40).json() == {"error": "no_photo"}


@pytest.mark.parametrize("radius", ["0", "-3", "9999", "nan", "wide"])
def test_an_impossible_cell_size_is_refused(client, radius):
    response = analyze(client, sample="smear", cell_radius=radius)
    assert (response.status_code, response.json()) == (422, {"error": "bad_cell_radius"})


def test_results_are_passed_on_once_they_exist(client):
    missing = client.get("/api/results")
    assert (missing.status_code, missing.json()) == (404, {"error": "no_results"})
    web.RESULTS.mkdir()
    (web.RESULTS / "test.json").write_text(json.dumps({"part": "test"}))
    assert client.get("/api/results").json() == {"part": "test"}


@pytest.mark.parametrize(
    "origin", ["http://evil.example", "null", "http://localhost.evil.example", "http://127.0.0.1:9"]
)
def test_a_request_from_another_site_is_refused(client, origin):
    response = client.post(
        "/api/analyze", files=[("sample", (None, "smear"))], headers={"origin": origin}
    )
    assert (response.status_code, response.json()) == (403, {"error": "foreign_origin"})


@pytest.mark.parametrize("host", ["127.0.0.1:8471", "localhost:8471"])
def test_the_page_may_call_its_own_server(client, host):
    headers = {"host": host, "origin": f"http://{host}"}
    response = client.post("/api/analyze", files=[("sample", (None, "smear"))], headers=headers)
    assert response.status_code == 200


def test_another_host_name_pointing_here_is_refused(client):
    """A site can make its own name resolve to 127.0.0.1 (DNS rebinding)."""
    response = client.get("/api/samples", headers={"host": "evil.example"})
    assert response.status_code == 400


def test_only_a_few_photos_are_counted_at_the_same_time(client, monkeypatch):
    running, most, lock = 0, 0, threading.Lock()
    count = web._run

    def slow_run(*args):
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        time.sleep(0.05)
        try:
            return count(*args)
        finally:
            with lock:
                running -= 1

    monkeypatch.setattr(web, "_run", slow_run)
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: analyze(client, sample="smear"), range(6)))
    assert [answer.status_code for answer in answers] == [200] * 6
    assert most <= web.COUNTED_AT_ONCE
