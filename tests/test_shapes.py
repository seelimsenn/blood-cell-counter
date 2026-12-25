"""The morph between the two methods lives in JavaScript; its geometry is checked with Node."""

import shutil
import subprocess
from pathlib import Path

import pytest


def test_shape_geometry():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    script = Path(__file__).with_name("shapes_check.mjs")
    done = subprocess.run([node, str(script)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
