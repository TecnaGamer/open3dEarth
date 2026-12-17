"""R2-4c-1 request hints, checked against separate and merged objects."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from compiler.tests.r25_lint import preflight

from compiler.tests import test_instr5 as i5
from compiler.web import facades, objects5, scan

TOOLS = i5.REPO / "research/places/r2/tools"
PIN = "5b04c17b6c86582b"
AREA = Path("tiles/fellspoint")
STAMP = [sys.executable, "-I", "-B", TOOLS / "stamp_bake.py"]


def load(path):
    return json.loads(path.read_bytes())


def test_bake_entry():
    for level in range(4):
        for parts, fits in [([True, True], True), ([True, False], False), ([None], False),
                            ([True, None], False), ([1], False), ([], False)]:
            assert objects5.bake_entry(level, parts) == dict(fits=fits, layout=2 if fits and level < 3 else 0)
    assert objects5.index_block([], [], False)["bake"] == dict(v=1, max_groups=24)


def check_index(index, original):
    assert index["objects"].pop("bake") == dict(v=1, max_groups=24)
    hints = [n["obj"].pop("bake") for n in index["nodes"] if "obj" in n]
    assert hints == [dict(fits=True, layout=2)] * 33
    assert index == original


@pytest.mark.skipif(not (i5.HAVE_REAL and i5.HAVE_SITE), reason="requires Fells build inputs")
def test_build_index(tmp_path):
    from compiler.web import build
    data = i5.DATA
    specs = {"waterfront": data / "derived/fells7_2026-12-09/waterfront.json",
             "pavilions.facts": data / "derived/pav1_2026-12-10/pavilion_facts.json",
             "plaza_paving": data / "derived/pav1_2026-12-10/paving_spec.json"}
    site = tmp_path / "site"
    report = build.build_site(i5.LEVEL, i5.REL, i5.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json",
                              site, data / "private/denylist.json", data / "cache/three-0.147.0", data,
                              section_specs=specs, facade_truth=i5.TRUTH, instr_classes="all",
                              instr_format=2, log=lambda *a: None)
    fresh = i5.check_reader_build(site, report["build"])
    reference = load(data / "instr5/site_r24b" / AREA / i5._site_base(i5.SITE).name / "index.json")
    reference["objects"]["files"] = fresh["objects"]["files"]
    reference["build"] = report["build"]
    check_index(fresh, reference)


@pytest.mark.skipif(not i5.HAVE_SITE, reason="requires Fells reference")
def test_scan_hints(tmp_path):
    base = i5._site_base(i5.SITE)
    index, lib = load(base / "index.json"), load(base / "materials.json")
    index["objects"]["files"] = dict(objects5.site_files(tmp_path))
    block = index["objects"]["bake"] = dict(v=1, max_groups=24)
    obj = index["nodes"][0]["obj"]
    for hint in [dict(fits=False, layout=2), dict(fits=True, layout=False), dict(fits=1, layout=2),
                 dict(fits=True, layout=1), None]:
        obj["bake"] = hint
        with pytest.raises(scan.ScanError, match="bake"):
            scan.scan_objects(tmp_path, base, index, lib, None, None)
    obj.pop("bake")
    for version in (True, 0, 2):
        block["v"] = version
        with pytest.raises(scan.ScanError, match="bake"):
            scan.scan_objects(tmp_path, base, index, lib, None, None)


def test_stamp_pin(tmp_path):
    src = i5.DATA / "instr5/site"
    base = src / AREA / PIN
    if not base.exists():
        pytest.skip("requires pinned 5b04")
    (tmp_path / "instr5").symlink_to(src.parent)
    child = tmp_path / "r2/trial"
    subprocess.run(["sh", TOOLS / "make_site_r2.sh", child], check=True,
                   env=dict(os.environ, O3E_DATA_ROOT=str(tmp_path)))
    subprocess.run([*STAMP, child], check=True)
    new = child / AREA / PIN
    latest = child / AREA / "latest.json"
    assert not latest.is_symlink() and load(latest) == {"build": PIN}
    path = new / "index.json"
    assert not path.is_symlink()
    check_index(load(path), load(base / "index.json"))
    for item in base.iterdir():
        if item.name != "index.json":
            link = new / item.name
            assert link.is_symlink() and link.samefile(item)
    assert hashlib.sha256(path.read_bytes()).hexdigest() in (child.parent / "run.log").read_text()
    assert subprocess.run([*STAMP, child]).returncode != 0


@pytest.fixture
def wide(tmp_path, request):
    meshes = [(str(x), np.array([[x, 0., 0.], [x, 1., 0.], [x, 0., 1.]]),
               None, None, np.array([[0, 1, 2]])) for x in (0, 256, 512)]
    return i5.write_case(tmp_path, meshes, lvl=1, xy=getattr(request, "param", (0, 0))).with_name("o.o3i")


def test_stamp_wide(tmp_path, wide):
    base = tmp_path / AREA / PIN
    (base / "o").mkdir(parents=True)
    file = "o/1_0_0.o3i.br"
    facades.brotli([(wide, base / file)], "compress")
    obj = dict(file=file, root=wide.read_bytes()[32:64].hex())
    index = dict(build=PIN, area="fellspoint", objects=dict(format=2),
                 nodes=[dict(id="1_0_0", lvl=1, obj=obj, geo={})])
    child = tmp_path / "r2/trial"
    child.mkdir(parents=True)
    (child / "tiles").symlink_to(tmp_path / "tiles")
    path = base / "index.json"
    for target in (index["objects"], obj):
        target["bake"] = {}
        path.write_text(json.dumps(index))
        assert subprocess.run([*STAMP, child]).returncode != 0
        assert (child / "tiles").is_symlink()
        del target["bake"]
    path.write_text(json.dumps(index))
    subprocess.run([*STAMP, child], check=True)
    stamped = load(child / AREA / PIN / "index.json")
    assert stamped["nodes"][0]["obj"]["bake"] == dict(fits=False, layout=0)


def test_worker_wide(wide):
    target = Path(os.environ.get("CARGO_TARGET_DIR", "/tmp/claude-1000/r24c1-target")).resolve()
    wasm = "wasm32-unknown-unknown"
    lib = subprocess.check_output(["rustc", "--print", "target-libdir", "--target", wasm], text=True)
    if not list(Path(lib.strip()).glob("libstd-*.rlib")):
        pytest.skip("requires installed wasm32 target")
    preflight(i5.REPO / "native")
    subprocess.run(["cargo", "build", "--offline", "--locked", "--release", "-j1", "-p", "o3e-reader",
                    "--features", "harness", "--target-dir", target, "--lib", "--target", wasm],
                   cwd=i5.REPO / "native", check=True)
    subprocess.run(["node", i5.JS / "r2_worker_test.mjs", target / wasm / "release/o3e_reader.wasm",
                    "", wide], check=True, timeout=120)


@pytest.mark.parametrize("merged", [False, True])
def test_empty_facade_gate(tmp_path, merged):
    from compiler.instr import records, shell
    from compiler.tests.test_r24b_frame import run_gate

    payloads = {b"FACD": records.encode_records({"layouts": []}),
                b"BSHL": shell.encode([], (0, 0)),
                b"FMAT": records.encode_records({"lib": {"stone_repeat": [1, 1]}, "b": []})}
    if merged:
        i5.write_case(tmp_path, [("x", np.eye(3), None, None, np.array([[0, 1, 2]]))])
        geo = i5.K.read((tmp_path / "o.o3i").read_bytes(), i5.ALL_TYPES)
        payloads.update({c["type"]: bytes(c["payload"]) for c in geo["chunks"]})
    obj = i5.K.write([dict(type=k, level=2, x=0, y=0, payload=v) for k, v in payloads.items()])
    (tmp_path / "o.o3i").write_bytes(obj)
    report = run_gate("quant_check", tmp_path / "m.json")
    assert report["frameFits"] is False
    assert report["frames"][-1]["reason"] == "empty class"


def test_empty_geometry_gates(tmp_path):
    from compiler.tests.test_r24b_frame import run_gate
    from compiler.instr import geom_l0
    manifest = i5.write_case(tmp_path, [("x", np.eye(3), None, None, np.array([[0, 1, 2]]))], lvl=0)
    obj = tmp_path / "o.o3i"
    parts = i5.K.read(obj.read_bytes(), i5.ALL_TYPES)["chunks"]
    grid = geom_l0.encode(0, 0, 1000, np.zeros((2, 2), int), np.ones((2, 2), bool),
                          np.array([[-1]]), [])
    obj.write_bytes(i5.K.write([dict(type=c["type"], level=0, x=0, y=0, payload=bytes(c["payload"]))
                                for c in parts] + [dict(type=b"HGRD", level=0, x=0, y=0, payload=grid)]))
    geom, quant = [run_gate(g, manifest) for g in ("geom_check", "quant_check")]
    assert geom["frames"] == quant["frames"]
    assert geom["frames"][-1]["reason"] == "empty class"
    assert not geom["frameFits"] and not quant["frameFits"]
