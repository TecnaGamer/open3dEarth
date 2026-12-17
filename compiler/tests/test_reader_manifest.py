"""C-3b/C-4b. Shared canonical vectors and a real sealed, rotated site in Node."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from compiler.tests.test_city_format2 import city
from compiler.tests.test_web_manifest import framed
from compiler.web import manifest

HERE = Path(__file__).parent
NODE = shutil.which("node")


def test_writer_vectors():
    vectors = json.loads((HERE / "manifest_vectors.json").read_bytes())
    for case in vectors["valid"]:
        obj = manifest.loads(case["input"].encode())
        data = manifest.canonical(obj)
        assert data == case["canonical"].encode()
        assert hashlib.sha256(data).hexdigest() == case["manifest_sha256"]
        assert manifest.pointer(obj) == {k: case[k] for k in ("manifest_sha256", "build")}
    for text in vectors["invalid"]:
        with pytest.raises(ValueError):
            manifest.canonical(manifest.loads(text.encode()))


@pytest.mark.skipif(not NODE, reason="requires Node")
def test_node_vectors():
    subprocess.run([NODE, HERE / "test_reader_manifest.mjs"], check=True)


@pytest.mark.skipif(not NODE, reason="requires Node")
def test_node_reader(tmp_path, city):
    wasm = Path(os.environ.get("O3E_READER_WASM", HERE.parent / "instr/js/o3e_reader.wasm"))
    data = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
    three = Path(os.environ.get("O3E_THREE") or data / "instr5/site/vendor/three.min.js")
    if not three.is_file() or not wasm.is_file() or wasm.stat().st_size <= 8:
        pytest.skip("needs local Three r147 and ABI 4 WASM")
    framed(tmp_path)
    city(instr_format=2)
    city("legacy")
    subprocess.run([NODE, HERE / "test_reader_manifest.mjs", tmp_path / "site", three, wasm], check=True,
                   timeout=120)
