"""VERIFY-3 V4: the BASELINE RECIPE (DESIGN.md 3.3): how B0 is built from the layer under test, as ONE function with a recorded digest.

    baseline_ops(layer) = the layer minus every op of the experimental families (terrain.sculpt, zone.set, rule.set); `note` and `review-mark` are inert and
    stay. If no op line remains, the baseline region has NO ops input (the flags-off, byte-identical path); otherwise it holds exactly the explicit edits E.
    baseline_region(region) = the region with its ops input replaced by that baseline layer (or removed) and the experimental region switches
    (params.terrain_sculpt) removed.

The recipe record (o3e.baseline_recipe/1) is canonical JSON; its digest goes into the Delta and the verification block, and a recheck refuses a verdict made
under another recipe. This module only DESCRIBES and filters; it never reads a release. `build_baseline` compiles the baseline into a private workspace by
calling the unchanged `pipeline_real.compile_region` (the compile wiring that does this automatically on every layered compile is V5)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from .. import canon

SCHEMA = "o3e.baseline_recipe/1"
EXPERIMENTAL_OPS = ("terrain.sculpt", "zone.set", "rule.set")            # == union of ops.schema.EXPERIMENTAL_FAMILIES (checked by a test)
INERT_OPS = ("note", "review-mark")
SWITCH_PARAMS = ("terrain_sculpt",)                                       # region switches that enable an experimental family
WORKSPACE = ".verify/baseline"                                            # private sibling workspace of the layered output


def record() -> dict:
    return {"schema": SCHEMA, "experimental_ops": list(EXPERIMENTAL_OPS), "inert_ops": list(INERT_OPS), "switch_params": list(SWITCH_PARAMS),
            "rule": "baseline_ops = layer minus every experimental op (inert ops stay); no op line left -> no ops input; params switches removed",
            "workspace": WORKSPACE, "verification_of_baseline": "off (recursion guard: the baseline layer contains no experimental op)"}


def digest() -> str:
    return canon.digest_obj(record())


def baseline_ops_text(layer_text: str):
    """-> (baseline layer text or None, removed op ids). The header line is kept verbatim; op order is kept."""
    lines = [ln for ln in layer_text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError("empty ops document")
    head, ops = lines[0], [json.loads(x) for x in lines[1:]]
    keep = [o for o in ops if o.get("op") not in EXPERIMENTAL_OPS]
    removed = [str(o.get("id")) for o in ops if o.get("op") in EXPERIMENTAL_OPS]
    if not keep:
        return None, removed
    return "\n".join([head] + [json.dumps(o, sort_keys=True, separators=(",", ":")) for o in keep]) + "\n", removed


def baseline_region(region: dict, name: str = "ops") -> dict:
    """the region of the baseline build: experimental switches removed; the ops input is dropped here (the caller re-pins the filtered layer when
    `baseline_ops_text` returned text, with ops.cli.pin_region)"""
    r = copy.deepcopy(region)
    r["inputs"].pop(name, None)
    for k in SWITCH_PARAMS:
        r.get("params", {}).pop(k, None)
    return r


def assert_baseline(layer_text) -> None:
    """recursion guard: a baseline layer must not contain an experimental op"""
    if layer_text is None:
        return
    for ln in layer_text.splitlines()[1:]:
        if ln.strip() and json.loads(ln).get("op") in EXPERIMENTAL_OPS:
            raise AssertionError("the baseline layer contains an experimental op")


def build_baseline(region_path, layer_path, workspace, data_root, name: str = "ops"):
    """compile the baseline of (region, layer) into `workspace` (a private directory); -> release directory of the baseline.
    The filtered layer is written under `data_root` (ops files must live under it) as `<layer>.baseline.ops.jsonl` next to the layer."""
    from ..ops import cli as ops_cli
    from ..real import pipeline_real as PR
    region = json.loads(Path(region_path).read_text())
    text, removed = baseline_ops_text(Path(layer_path).read_text())
    assert_baseline(text)
    base = baseline_region(region, name)
    workspace = Path(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    if text is not None:
        lay = Path(str(layer_path) + ".baseline.ops.jsonl")
        lay.write_text(text)
        base, side, _ = ops_cli.pin_region(base, lay, Path(data_root), name)
        Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
    rp = workspace / "baseline.region.json"
    rp.write_text(json.dumps(base, sort_keys=True))
    PR.compile_region(rp, workspace / "out", Path(data_root))
    rels = sorted((workspace / "out" / "releases").iterdir())
    return rels[0], removed
