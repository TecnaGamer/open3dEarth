"""CAL-0: constant registry loader and scanner.

ONE authoritative rule: every module-level numeric constant of the audited modules, and every numeric key under
`params` of a region file, has exactly one entry in `registry.json` (id, label, role, evidence). The scanner is the
only definition of "module-level numeric constant"; the test (compiler/tests/test_cal0.py) calls it.

A constant is any module-level assignment to a plain name (also tuple targets, or an item of a name such as
`TABLE["k"] = ...`) whose value subtree contains an int/float literal (bool excluded). Decision tables that mix
strings and numbers (FAMILIES, STYLE_SETS) therefore count. Nothing here imports the audited modules, so scanning
has no side effects and no dependency on numpy or the adapters.
"""
from __future__ import annotations

import ast
import glob
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registry.json")
REGION_GLOB = "compiler/real/regions/*.json"

AUDITED = (
    "compiler/adapters/beamng/road.py",
    "compiler/adapters/beamng/facade.py",
    "compiler/adapters/beamng/trees.py",
    "compiler/adapters/beamng/look.py",
    "compiler/real/materials.py",
    "compiler/real/kerb_osm.py",
    "compiler/real/scene_osm.py",
)
LABELS = ("MEASURED", "INFERRED", "GUESS", "STANDARD")
ROLES = ("world_prior", "look", "tolerance", "format", "construction", "derived")


def _has_number(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)
               for n in ast.walk(node))


def _target_names(t: ast.AST):
    if isinstance(t, ast.Name):
        yield t.id
    elif isinstance(t, (ast.Tuple, ast.List)):
        for e in t.elts:
            yield from _target_names(e)
    elif isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name):
        yield t.value.id


def scan_source(src: str) -> dict:
    """name -> {"line": first line, "src": normalised source of the value(s), "sha256": digest of that source}."""
    out: dict = {}
    for s in ast.parse(src).body:
        if not isinstance(s, (ast.Assign, ast.AnnAssign)) or s.value is None or not _has_number(s.value):
            continue
        targets = s.targets if isinstance(s, ast.Assign) else [s.target]
        text = ast.unparse(s.value)
        for t in targets:
            for name in _target_names(t):
                if name.startswith("__"):
                    continue
                prev = out.get(name)
                full = text if prev is None else prev["src"] + "\n" + text
                out[name] = {"line": prev["line"] if prev else s.lineno, "src": full,
                             "sha256": hashlib.sha256(full.encode()).hexdigest()}
    return out


def scan_module(rel_path: str, root: str = ROOT) -> dict:
    with open(os.path.join(root, rel_path), encoding="utf-8") as f:
        return scan_source(f.read())


def region_param_keys(root: str = ROOT) -> dict:
    """Top-level `params` keys whose value holds a number, across all region files -> sorted list of files."""
    def num(o):
        if isinstance(o, dict):
            return any(num(v) for v in o.values())
        if isinstance(o, list):
            return any(num(v) for v in o)
        return isinstance(o, (int, float)) and not isinstance(o, bool)
    out: dict = {}
    for p in sorted(glob.glob(os.path.join(root, REGION_GLOB))):
        with open(p, encoding="utf-8") as f:
            params = json.load(f).get("params", {})
        for k, v in params.items():
            if num(v):
                out.setdefault(k, []).append(os.path.basename(p))
    return out


def py_id(rel: str, name: str) -> str:
    return f"{rel}::{name}"


def region_id(key: str) -> str:
    return f"region_params::{key}"


def load_registry(path: str = REGISTRY_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def expected_ids(root: str = ROOT) -> set:
    ids = set()
    for rel in AUDITED:
        ids |= {py_id(rel, n) for n in scan_module(rel, root)}
    ids |= {region_id(k) for k in region_param_keys(root)}
    return ids


def check(registry: dict, root: str = ROOT) -> dict:
    """Return {"unregistered": [...], "stale": [...], "bad_entries": [...], "drift": [...]} (drift is informational)."""
    ents = registry.get("entries", {})
    exp = expected_ids(root)
    bad = []
    for k, e in sorted(ents.items()):
        if e.get("label") not in LABELS:
            bad.append(f"{k}: label {e.get('label')!r}")
        if e.get("role") not in ROLES:
            bad.append(f"{k}: role {e.get('role')!r}")
        if not str(e.get("evidence", "")).strip():
            bad.append(f"{k}: empty evidence")
    drift = []
    for rel in AUDITED:
        cur = scan_module(rel, root)
        for n, info in cur.items():
            e = ents.get(py_id(rel, n))
            if e and e.get("value_sha256") != info["sha256"]:
                drift.append(py_id(rel, n))
    return {"unregistered": sorted(exp - set(ents)), "stale": sorted(set(ents) - exp), "bad_entries": bad,
            "drift": sorted(drift)}
