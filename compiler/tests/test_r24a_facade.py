"""T-A1 on the installed offline toolchain and pinned local Fells site."""
import os
from pathlib import Path
import subprocess

import pytest

from compiler.tests.r25_lint import preflight


def test_facade_raw():
    root = Path(__file__).resolve().parents[2]
    data = Path(os.environ.get("O3E_DATA_ROOT", Path.home() / "open3dearth-data"))
    site = data / "instr5/site/tiles/fellspoint/5b04c17b6c86582b"
    if not (site / "index.json").is_file():
        pytest.skip("requires local INSTR-5 Fells site")
    target = Path(os.environ.get("CARGO_TARGET_DIR", "/tmp/claude-1000/r24a-target")).resolve()
    wasm = "wasm32-unknown-unknown"
    lib = subprocess.check_output(["rustc", "--print", "target-libdir", "--target", wasm], text=True)
    if not list(Path(lib.strip()).glob("libstd-*.rlib")):
        pytest.skip("requires installed wasm32 target")
    for args in (["--bin", "r2_blob"], ["--lib", "--target", wasm]):
        preflight(root / "native")
        subprocess.run(["nice", "-n", "19", "cargo", "build", "--offline", "--locked",
                        "--release", "-j1", "-p", "o3e-reader", "--features", "harness",
                        "--target-dir", target, *args], cwd=root / "native", check=True)
    subprocess.run(["nice", "-n", "19", "node", Path(__file__).with_suffix(".mjs"),
                    target / wasm / "release/o3e_reader.wasm", target / "release/r2_blob", site],
                   cwd=root, check=True, timeout=300)
