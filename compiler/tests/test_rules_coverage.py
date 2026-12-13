"""EDIT-18 / EDIT-16 R0: knob registry coverage, ratchet, hash pin, fail-first planted knobs (mutants)."""
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from compiler.rules import registry as R

REPO = R.REPO


def _tree(tmp_path) -> Path:
    """a scan-only copy of the code (compiler/real, compiler/adapters, region files) for planting mutants"""
    for sd in R.SCAN_DIRS:
        shutil.copytree(REPO / sd, tmp_path / sd, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return tmp_path


def _plant(root: Path, rel: str, text: str):
    with open(root / rel, "a") as f:
        f.write("\n" + text + "\n")


def test_real_repo_passes():
    assert R.check() == []


def test_registry_schema_and_pin():
    d = R.load()
    assert R.validate_schema(d["registry"]) == []
    assert d["pin"] == R.digest(d["registry"], d["constants"])


def test_scan_finds_the_keys_the_regex_scan_missed():
    sc = R.scan()
    for k in ("kerb_corner_clear_mm", "ramp_merge", "ramp_width_mm", "ramp_shape", "ramp_run_mm", "kerb_gate_min_mm", "corridor_v1"):
        assert k in sc["params"], k
    assert not (set(R.region_keys()) - set(sc["params"]))


@pytest.mark.parametrize("code,needle", [
    ('def _x(P):\n    return P.get("zz_new_knob_mm", 5)', "UNREGISTERED param 'zz_new_knob_mm'"),
    ('def _x(P):\n    return P["zz_sub_knob"]', "UNREGISTERED param 'zz_sub_knob'"),
    ('def _x(sb):\n    return sb.P.get("zz_attr_knob")', "UNREGISTERED param 'zz_attr_knob'"),
    ('def _x(region):\n    return region["params"].get("zz_region_knob")', "UNREGISTERED param 'zz_region_knob'"),
    ('def _x(P):\n    return "zz_in_knob" in P', "UNREGISTERED param 'zz_in_knob'"),
    ('def _x(P):\n    return param(P, "zz_helper_knob")', "UNREGISTERED param 'zz_helper_knob'"),
    ("ZZ_NEW_TUNING_MM = 1234", "UNCLASSIFIED constant compiler/real/geodesy.py:ZZ_NEW_TUNING_MM"),
    ("ZZ_NEW_TABLE = {'a': 1.5, 'b': 2}", "UNCLASSIFIED constant compiler/real/geodesy.py:ZZ_NEW_TABLE"),
])
def test_planted_knob_fails_first(tmp_path, code, needle):
    root = _tree(tmp_path)
    assert R.check(root=root) == []                      # the copy passes before planting (fail-first baseline)
    _plant(root, "compiler/real/geodesy.py", code)
    v = R.check(root=root)
    assert any(needle in m for m in v), v


def test_local_variable_named_P_is_not_a_knob(tmp_path):
    root = _tree(tmp_path)
    _plant(root, "compiler/real/geodesy.py", 'def _y():\n    P = dict(a=1)\n    return P["zz_local"]')
    assert R.check(root=root) == []


def test_planted_adapter_knob_must_be_in_adapter_section(tmp_path):
    root = _tree(tmp_path)
    _plant(root, "compiler/adapters/beamng/facade.py", 'def _z(sb):\n    return sb.P.get("zz_adapter_knob")')
    assert any("UNREGISTERED adapter param 'zz_adapter_knob'" in m for m in R.check(root=root))


def test_core_reading_an_adapter_knob_fails_engine_neutrality():
    d = R.load()
    d["registry"] = copy.deepcopy(d["registry"])
    k = dict(d["registry"]["core"][0])
    d["registry"]["adapters"].setdefault("beamng", []).append(k)       # same id read by core code
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert any("ENGINE-NEUTRALITY" in m for m in R.check(data=d))


def test_deleting_registry_entry_fails():
    d = R.load()
    d["registry"] = copy.deepcopy(d["registry"])
    gone = d["registry"]["core"].pop(5)["id"]
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert any(gone in m and "UNREGISTERED" in m for m in R.check(data=d))


def test_editing_registry_without_repin_fails():
    d = R.load()
    d["registry"] = copy.deepcopy(d["registry"])
    d["registry"]["core"][0]["doc"] += " x"
    assert any(m.startswith("PIN") for m in R.check(data=d))


def test_dead_knob_fails_unless_deprecated():
    d = R.load()
    d["registry"] = copy.deepcopy(d["registry"])
    d["registry"]["core"].append({"id": "zz_dead", "kind": "param", "type": "int", "default": 1, "bounds": None, "scope": ["region"],
                                  "owner": "x", "doc": "d", "status": "seeded"})
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert any("DEAD knob 'zz_dead'" in m for m in R.check(data=d))
    d["registry"]["core"][-1]["status"] = "deprecated"
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert R.check(data=d) == []


def test_ratchet_cannot_grow_and_must_be_lowered():
    d = R.load()
    n = d["ratchet"]["legacy_count"]
    assert n == len(d["constants"]["legacy"])
    d["ratchet"] = {"legacy_count": n - 1}                # legacy grew relative to the ratchet
    assert any("RATCHET" in m and f"{n} > ratchet {n - 1}" in m for m in R.check(data=d))
    # promote/exempt one legacy constant (legacy shrinks) but leave ratchet unchanged -> must fail until lowered
    d = R.load()
    d["constants"] = copy.deepcopy(d["constants"])
    sym = d["constants"]["legacy"].pop()
    d["constants"]["exempt"][sym] = "math"
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert any("lower ratchet.json" in m for m in R.check(data=d))
    d["ratchet"] = {"legacy_count": n - 1}
    assert R.check(data=d) == []


def test_new_constant_cannot_be_smuggled_into_legacy(tmp_path):
    root = _tree(tmp_path)
    _plant(root, "compiler/real/geodesy.py", "ZZ_SMUGGLED = 7")
    d = R.load()
    d["constants"] = copy.deepcopy(d["constants"])
    d["constants"]["legacy"].append("compiler/real/geodesy.py:ZZ_SMUGGLED")     # ratchet still old -> grows
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert any("RATCHET" in m for m in R.check(root=root, data=d))


def test_stale_and_bad_exempt_reason():
    d = R.load()
    d["constants"] = copy.deepcopy(d["constants"])
    d["constants"]["exempt"]["compiler/real/nope.py:GONE"] = "whatever"
    d["pin"] = R.digest(d["registry"], d["constants"])
    v = R.check(data=d)
    assert any("STALE classification" in m for m in v) and any("not in" in m for m in v)


def test_registered_constant_default_matches_code():
    d = R.load()
    d["registry"] = copy.deepcopy(d["registry"])
    k = next(x for x in d["registry"]["core"] if x["id"] == "const.FACADE_BAY_MM")
    assert k["default"] == 2400
    k["default"] = 2500
    d["pin"] = R.digest(d["registry"], d["constants"])
    assert any("!= in-code value" in m for m in R.check(data=d))


def test_cli_check_list_explain():
    def run(*a):
        return subprocess.run([sys.executable, "-I", str(REPO / "compiler")] + ["registry", *a], cwd=REPO, capture_output=True, text=True)
    assert run("check").returncode == 0
    assert "kerb_default_mm" in run("list").stdout
    assert "adapter.beamng.CLEAR_ABOVE_GROUND_M" in run("list", "--adapter", "beamng").stdout
    assert run("explain", "kerb_default_mm").returncode == 0
    assert run("explain", "nope").returncode == 2
