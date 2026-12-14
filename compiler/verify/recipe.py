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
import hashlib
import json
import os
from pathlib import Path

from .. import canon

GC_KEEP_BASELINES = 2           # VERIFY-9 M3: the newest baseline generations kept in `<out>.verify/baseline` (the current one + one previous: an edit loop alternates)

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


def baseline_ops_digest(layer_text: str) -> str:
    """the digest the baseline build's ops input has (the filtered layer text written verbatim and pinned by sha256 of its bytes), or "none"""
    text, _ = baseline_ops_text(layer_text)
    return "none" if text is None else "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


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


class StaleBaseline(RuntimeError):
    """the baseline release the workspace holds is not the build of (region, layer) under the recipe"""


def check_baseline_release(rel_dir, base_region: dict, text) -> None:
    """a baseline release is accepted only when its OWN manifest says it is the flags-off build of `base_region` with the recipe's baseline layer:
    every region param equals the manifest's, no experimental switch, and the ops input is exactly the baseline layer (or absent when `text` is None)"""
    m = json.loads((Path(rel_dir) / "manifest.json").read_bytes())
    P = (m.get("config") or {}).get("params") or {}
    for k, v in (base_region.get("params") or {}).items():
        if canon.digest_obj(P.get(k)) != canon.digest_obj(v):
            raise StaleBaseline(f"baseline release {Path(rel_dir).name[:12]} has params.{k} = {P.get(k)!r}, the recipe's region says {v!r} (stale workspace)")
    for k in SWITCH_PARAMS:
        if k in P:
            raise StaleBaseline(f"baseline release carries the experimental switch {k}")
    ops = [i for i in m.get("inputs", []) if i.get("name") == "ops"]
    want = None if text is None else "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
    if (ops[0].get("digest") if len(ops) == 1 else (None if not ops else "many")) != want:
        raise StaleBaseline(f"baseline release ops input {[o.get('digest') for o in ops]} is not the recipe's baseline layer ({want})")


def build_baseline(region_path, layer_path, workspace, data_root, name: str = "ops", namespace: str = "o3e-default", layer_text=None):
    """compile the baseline of (region, layer) into a private directory KEYED BY THE DIGEST of (baseline region, recipe) under `workspace` (a persistent
    workspace never hands back another configuration's release); -> (release directory CURRENT names, removed op ids). The release is checked against its
    own manifest (check_baseline_release) before it is returned: a stale one is refused (StaleBaseline), never silently used.
    The filtered layer is written under `data_root` (ops files must live under it) as `<layer>.baseline.ops.jsonl` next to the layer."""
    from .. import build
    from ..ops import cli as ops_cli
    from ..real import pipeline_real as PR
    region = json.loads(Path(region_path).read_text())
    text, removed = baseline_ops_text(Path(layer_path).read_text() if layer_text is None else layer_text)     # layer_text: the compile's ONE read of the layer
    assert_baseline(text)
    base = baseline_region(region, name)
    if text is not None:
        lay = Path(str(layer_path) + ".baseline.ops.jsonl")
        tmp = lay.with_name(lay.name + f".{os.getpid()}.tmp")           # VERIFY-9 L5: atomic (a reader never sees half a layer)
        tmp.write_text(text)
        os.replace(tmp, lay)
        base, side, _ = ops_cli.pin_region(base, lay, Path(data_root), name)
        tmp = Path(str(lay) + f".provenance.json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(side, sort_keys=True))
        os.replace(tmp, Path(str(lay) + ".provenance.json"))
    key = canon.hex_of(canon.digest_obj({"region": base, "recipe": digest(), "namespace": namespace}))[:32]
    ws = Path(workspace) / key
    ws.mkdir(parents=True, exist_ok=True)
    rp = ws / "baseline.region.json"
    rp.write_text(json.dumps(base, sort_keys=True))
    PR.compile_region(rp, ws / "out", Path(data_root), namespace)
    rel = build.current_release(ws / "out")
    if rel is None:
        raise StaleBaseline("the baseline compile committed no release (no CURRENT)")
    check_baseline_release(rel, base, text)
    return rel, removed
