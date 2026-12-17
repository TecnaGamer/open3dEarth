"""T-B1 through T-B8 on the installed offline toolchain and pinned local Fells site."""
import json
import os
from pathlib import Path
import subprocess

import numpy as np
import pytest

from compiler.tests.r25_lint import preflight

from compiler.tests.test_instr5 import JS, write_case


def test_class_frames():
    root = Path(__file__).resolve().parents[2]
    data = Path(os.environ.get("O3E_DATA_ROOT", Path.home() / "open3dearth-data"))
    site = data / "instr5/site/tiles/fellspoint/5b04c17b6c86582b"
    if not (site / "index.json").is_file():
        pytest.skip("requires local INSTR-5 Fells site")
    target = Path(os.environ.get("CARGO_TARGET_DIR", "/tmp/claude-1000/r24b-target")).resolve()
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


@pytest.mark.parametrize("level,width,error,budget", [(1, 512, 3907, 3100), (0, 2048, 15625, 3100),
                                                     (2, 128, 977, 2000)])
@pytest.mark.parametrize("gate", ["geom_check", "quant_check"])
def test_gate_frame_verdict(tmp_path, gate, level, width, error, budget):
    # Each classic draw is just 1 m wide. Only the shared frame spans the tile.
    meshes = [(str(x), np.array([[x, 0., 0.], [x, 1., 0.], [x, 0., 1.]]),
               None, None, np.array([[0, 1, 2]])) for x in (0, width // 2, width)]
    manifest = write_case(tmp_path, meshes, lvl=level)
    tile = run_gate(gate, manifest)
    frame, = tile["frames"]
    assert frame["verdict"] == dict(fits=error <= budget, errorUm=error, budgetUm=budget,
                                    level=level, extent=width)
    assert tile["frameFits"] is (error <= budget)


def run_gate(gate, manifest):
    arg = manifest if gate == "geom_check" else manifest.with_name("o.o3i")
    result = subprocess.run(["node", JS / f"{gate}.mjs", arg], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr or result.stdout
    tile, = json.loads(result.stdout)["objects"]
    return tile


@pytest.mark.parametrize("gate", ["geom_check", "quant_check"])
def test_non_mm_geometry_is_classic_only(tmp_path, gate):
    from compiler.instr.geom2 import encode_tile

    def encode(meshes):
        return encode_tile([(p // 2, n, uv, t) for p, n, uv, t in meshes], q_um=2000)

    meshes = [("x", np.eye(3), None, None, np.array([[0, 1, 2]]))]
    tile = run_gate(gate, write_case(tmp_path, meshes, encode=encode))
    assert tile["frameFits"] is False
    frame, = tile["frames"]
    assert frame["reason"] == "unsupported quantum"
    assert frame["verdict"]["fits"] is False
