"""R2-4g offline reader traversal against the pinned local index and Three r147."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


def test_reader_bounds():
    data = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
    site = data / "r2/r24d"
    if not shutil.which("node") or not (site / "vendor/three.min.js").is_file() or not (
            site / "tiles/fellspoint/11d01dc0870ed760/index.json").is_file():
        pytest.skip("requires node and local R2-4d site")
    subprocess.run(["node", Path(__file__).with_suffix(".mjs")], check=True, timeout=30)
