"""R2-3c. Local test site, production WASM, real workers and three r147, simulated GL."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from compiler.tests.r25_lint import preflight

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
BUILD = "5b04c17b6c86582b"
TARGET = "wasm32-unknown-unknown"


def test_chunks(tmp_path):
    if not all(shutil.which(tool) for tool in ("node", "rustc", "cargo")):
        pytest.skip("requires node and rust")
    if not (DATA / "instr5/site/tiles/fellspoint" / BUILD / "index.json").exists():
        pytest.skip("requires local INSTR-5 Fells site")
    lib = subprocess.check_output(["rustc", "--print", "target-libdir", "--target", TARGET], text=True)
    if not list(Path(lib.strip()).glob("libstd-*.rlib")):
        pytest.skip("requires wasm32 target")
    target = Path(os.environ.get("CARGO_TARGET_DIR", tmp_path / "target")).resolve()
    subprocess.run(["node", "--input-type=module", "-e",
                    "import {checkHold} from './compiler/instr/js/bench_kernels.mjs'; checkHold()"],
                   cwd=ROOT, check=True)
    preflight(ROOT / "native")
    subprocess.run(["nice", "-n", "19", "cargo", "build", "--offline", "--locked", "-j1", "--release",
                    "-p", "o3e-reader", "--lib", "--target", TARGET, "--target-dir", target],
                   cwd=ROOT / "native", check=True)
    (tmp_path / "instr5").symlink_to(DATA / "instr5", target_is_directory=True)
    site = tmp_path / "r2/site"
    subprocess.run(["sh", ROOT / "research/places/r2/tools/make_site_r2.sh", site,
                    target / TARGET / "release/o3e_reader.wasm"],
                   env=dict(os.environ, O3E_DATA_ROOT=str(tmp_path)), check=True)
    baseline = tmp_path / "reader-282980f.js"
    baseline.write_bytes(subprocess.check_output(
        ["git", "show", "282980f:compiler/web/static/reader.js"], cwd=ROOT))
    # Avoid multi-GiB virtual reservations per worker under the local address-space cap.
    subprocess.run(["nice", "-n", "19", "node", "--max-old-space-size=4096",
                    "--disable-wasm-trap-handler", "--wasm-max-mem-pages=8192",
                    Path(__file__).with_suffix(".mjs"), site, BUILD, baseline],
                   cwd=ROOT, check=True, timeout=180)


@pytest.mark.parametrize("options", ["", "&speed=30&sms=1.5", "&speed=30&sms=1.5&prof=1",
                                     "&speed=30&sms=0&prof=1&fix=8"])
def test_core_default_off_replay(options):
    from compiler.tests import test_reader2_prof as prof

    if not shutil.which("node") or not prof.THREE.is_file():
        pytest.skip("needs node and three r147")
    old = subprocess.check_output(
        ["git", "show", "126e41ff1ed7a5ad85f005db4c13bffbbca377d9:compiler/web/static/reader.js"],
        cwd=ROOT, text=True)
    query = "fly=street&dur=2" + options
    current = prof.simulate(query)
    if "prof=1" in options:
        assert current["result"]["core"]["why"] == "off"
    # R2-4g. On the speed-30 arms the old root prunes a child from frame 94.
    # Correct only the historical fixture bounds and retain exact trace equality.
    assert json.dumps(current) == json.dumps(prof.simulate(query, old, historical_bounds=True))


@pytest.mark.parametrize("stage", ["glue", "worker-init"])
def test_unprofiled_startup_fallback(stage):
    from compiler.tests import test_reader2_prof as prof

    if not shutil.which("node") or not prof.THREE.is_file():
        pytest.skip("needs node and three r147")
    reader = prof.READER.read_text()
    if stage == "worker-init":
        # The R1 simulator lacks module imports. Stub preparation and fail only the core constructor.
        reader = reader.replace("async function prepareCore(){",
                                "async function prepareCore(){readBlob=()=>{};return null;")
        reader = reader.replace("function spawnTileWorkers(url){",
                                "function spawnTileWorkers(url){if(url.endsWith('/core_worker.mjs'))throw Error(url);")
    requested = prof.simulate(prof.Q.replace("core=0", "core=1"), reader)
    core = requested["result"].pop("core")
    assert core["on"] is False and core["why"] == stage
    assert core["fallbacks"] == [{"stage": stage}]
    assert requested == prof.simulate(prof.Q + "&fix=10")
