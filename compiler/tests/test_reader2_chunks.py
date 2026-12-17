"""R2-3c. Local test site, production WASM, real workers and three r147, simulated GL."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from compiler.web import manifest, objects5

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
AREA = Path("tiles/fellspoint")


def fells_site(tmp):
    """Project the frozen objects through the current site inventory and digest store."""
    archive = DATA / "instr5/site_r24c2"
    src = archive / AREA / "11d01dc0870ed760"
    if not shutil.which("node") or not (src / "index.json").is_file():
        pytest.skip("requires node and local Fells archive")
    site = tmp / "site"
    files = objects5.site_files(site)
    for name in ("vendor", "materials", "index.html", "reader.css"):
        (site / name).symlink_to(archive / name)
    for name in ("reader.js", "view.js", "fly.js"):
        shutil.copyfile(ROOT / "compiler/web/static" / name, site / name)
    index = json.loads((src / "index.json").read_bytes())
    index["objects"] = objects5.index_block(index["objects"]["classes"], files, True)
    for node in index["nodes"]:
        obj = node["obj"]
        stored = (src / obj["file"]).read_bytes()
        sha = obj["sha256"] = hashlib.sha256(stored).hexdigest()
        path = site / "objects" / sha[:2] / (sha + ".o3i.br")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(stored)
    materials = (src / "materials.json").read_bytes()
    pin = manifest.seal(index, materials, "sha256:" + "1" * 64, 6347, [2048, 512, 128], index["sun"])
    base = site / AREA / pin["build"]
    base.mkdir(parents=True)
    (base / "index.json").write_text(json.dumps(index))
    (base / "materials.json").write_bytes(materials)
    (base / "o").symlink_to(src / "o")
    (base.parent / "latest.json").write_text(json.dumps(pin))
    return site


def build_id(site):
    return json.loads((site / AREA / "latest.json").read_bytes())["build"]


def test_default_fells(tmp_path):
    site = fells_site(tmp_path)
    previous = tmp_path / "reader-71345ca.js"
    previous.write_bytes(subprocess.check_output(["git", "show", "71345ca:compiler/web/static/reader.js"], cwd=ROOT))
    subprocess.run(["node", Path(__file__).with_suffix(".mjs"), site, build_id(site), "defaults", previous],
                   cwd=ROOT, check=True, timeout=180)


def test_chunks(tmp_path):
    site = fells_site(tmp_path)
    subprocess.run(["node", "--input-type=module", "-e",
                    "import {checkHold} from './compiler/instr/js/bench_kernels.mjs'; checkHold()"],
                   cwd=ROOT, check=True)
    baseline = tmp_path / "reader-282980f.js"
    baseline.write_bytes(subprocess.check_output(
        ["git", "show", "282980f:compiler/web/static/reader.js"], cwd=ROOT))
    # Avoid multi-GiB virtual reservations per worker under the local address-space cap.
    subprocess.run(["nice", "-n", "19", "node", "--max-old-space-size=4096",
                    "--disable-wasm-trap-handler", "--wasm-max-mem-pages=8192",
                    Path(__file__).with_suffix(".mjs"), site, build_id(site), baseline],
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
    query = "core=0&bake=0&fly=street&dur=2" + options
    current = prof.simulate(query)
    before = subprocess.check_output(["git", "show", "71345ca:compiler/web/static/reader.js"], cwd=ROOT, text=True)
    assert current == prof.simulate(query, before)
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
