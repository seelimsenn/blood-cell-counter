import io
import zipfile

import pytest

from cellcount.dataset import clean_boxes, extract_archive, parse_annotation

XML = """<annotation><filename>BloodImage_00001.jpg</filename>
<size><width>640</width><height>480</height><depth>3</depth></size>
<object><name>WBC</name><bndbox><xmin>260</xmin><ymin>177</ymin><xmax>491</xmax><ymax>376</ymax></bndbox></object>
<object><name>RBC</name><bndbox><xmin>10</xmin><ymin>20</ymin><xmax>110</xmax><ymax>120</ymax></bndbox></object>
<object><name>Platelets</name><bndbox><xmin>1</xmin><ymin>2</ymin><xmax>30</xmax><ymax>40</ymax></bndbox></object>
</annotation>"""


def test_parse_annotation_maps_names_and_keeps_platelets_apart():
    labels = parse_annotation(XML)
    assert labels.wbc == ((260, 177, 491, 376),)
    assert labels.rbc == ((10, 20, 110, 120),)
    assert labels.platelets == ((1, 2, 30, 40),)


def test_clean_boxes_drops_empty_boxes():
    assert clean_boxes([(504, 337, 504, 337), (0, 0, 100, 100)]) == ((0, 0, 100, 100),)


def test_clean_boxes_drops_a_cell_labelled_twice_but_keeps_overlapping_neighbours():
    cell, same_cell, neighbour = (0, 0, 100, 100), (2, 1, 101, 101), (40, 0, 140, 100)
    assert clean_boxes([cell, same_cell, neighbour]) == (cell, neighbour)


def archive(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, content in files.items():
            z.writestr(f"BCCD_Dataset-abc/{name}", content)
    return buffer.getvalue()


def test_extract_archive_keeps_only_images_annotations_lists_and_licence(tmp_path):
    raw = archive(
        {
            "LICENSE": b"MIT",
            "export.py": b"print()",
            "BCCD/JPEGImages/BloodImage_00001.jpg": b"jpg",
            "BCCD/Annotations/BloodImage_00001.xml": XML.encode(),
            "BCCD/ImageSets/Main/test.txt": b"BloodImage_00001\n",
        }
    )
    extract_archive(raw, tmp_path, expected_digest=None)
    found = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert found == [
        "LICENSE",
        "annotations/BloodImage_00001.xml",
        "images/BloodImage_00001.jpg",
        "lists/test.txt",
    ]


def test_extract_archive_refuses_changed_content(tmp_path):
    raw = archive({"BCCD/JPEGImages/BloodImage_00001.jpg": b"tampered"})
    with pytest.raises(ValueError, match="does not match"):
        extract_archive(raw, tmp_path, expected_digest="0" * 64)
    assert not any(tmp_path.iterdir())
