"""Knob registry: load, scan, check, explain. Engine-neutral core + adapter-scoped sections (EDIT-16 I5).

Files (all in this directory, canonical JSON):
  registry.json   knobs: {"schema", "core": [knob...], "adapters": {name: [knob...]}}
  constants.json  classification of module-level tuning constants: {"exempt": {"file:NAME": reason}, "legacy": ["file:NAME"...]}
  ratchet.json    {"legacy_count": N}  may only decrease
  registry.pin    sha256 of the canonical bytes of registry.json + constants.json (hash pin)
A knob is a region param (kind "param", id = the region-file key) or a promoted constant (kind "constant", id "const.<FILE>.<NAME>",
symbol "file:NAME"). Scanning is AST only (no regex over source text)."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SCAN_DIRS = ("compiler/real", "compiler/adapters")
SCHEMA = "o3e.knob_registry/1"
KINDS = ("param", "constant")
TYPES = ("int", "float", "bool", "str", "list", "dict")
SCOPES = ("region", "class", "zone")
STATUS = ("seeded", "curated", "deprecated")
EXEMPT_REASONS = ("invariant", "format", "math", "unit")
_CONST_NAME = re.compile(r"^_?[A-Z][A-Z0-9_]*$")
# files whose bare `P` is NOT the region params: facade's per-facade plan dict; bridges' P = the module PARAMS table
# (covered by the constant PARAMS in compiler/real/bridges/params.py)
NOT_REGION_P = ("compiler/adapters/beamng/facade.py", "compiler/real/bridges/supports.py",
                "compiler/real/bridges/structure_type.py")
SCOPED_ACCESSORS = ("rule", "rule_item")   # RULES-1/3: method names of the zone-aware accessors (OsmSceneBuilder.rule / rule_item); scan recognises them as scoped reads
ITEM_TYPES = ("int",)                       # zone-scopable table knobs: dict of int
INDEX_KEY = re.compile(r"[a-z0-9_*]{1,32}\Z")
_PARAMLIKE = re.compile(r"(^|\.)P$|params")


def canon(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True) + "\n").encode()


def digest(registry: dict, constants: dict) -> str:
    h = hashlib.sha256()
    h.update(canon(registry))
    h.update(b"\x00")
    h.update(canon(constants))
    return "sha256:" + h.hexdigest()


def load(d: Path = HERE) -> dict:
    j = lambda n: json.loads((d / n).read_text())
    return {"registry": j("registry.json"), "constants": j("constants.json"), "ratchet": j("ratchet.json"),
            "pin": (d / "registry.pin").read_text().strip()}


# ---- AST scan ---------------------------------------------------------------------------------------------------------
def _py_files(root: Path):
    for sd in SCAN_DIRS:
        for p in sorted((root / sd).rglob("*.py")):
            if "tests" in p.relative_to(root).parts or "__pycache__" in p.parts:
                continue
            yield p


def _is_num(n) -> bool:
    return isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)


def _numeric_value(n) -> bool:
    """module-level value that is a tuning number, tuple/list/set/dict containing one (no calls, no names)."""
    if _is_num(n):
        return True
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        return _numeric_value(n.operand)
    if isinstance(n, ast.BinOp):
        return _numeric_value(n.left) and _numeric_value(n.right)
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
        return any(_numeric_value(e) for e in n.elts) and all(_pure(e) for e in n.elts)
    if isinstance(n, ast.Dict):
        return any(_numeric_value(v) for v in n.values) and all(k is not None and _pure(k) for k in n.keys) \
            and all(_pure(v) for v in n.values)
    return False


def _pure(n) -> bool:
    if isinstance(n, ast.Constant):
        return True
    if isinstance(n, ast.UnaryOp):
        return _pure(n.operand)
    if isinstance(n, ast.BinOp):
        return _pure(n.left) and _pure(n.right)
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
        return all(_pure(e) for e in n.elts)
    if isinstance(n, ast.Dict):
        return all(k is not None and _pure(k) for k in n.keys) and all(_pure(v) for v in n.values)
    return False


def _lit(n):
    try:
        return ast.literal_eval(n)
    except Exception:
        return None


def _plike(node, local) -> bool:
    """receiver looks like the region params dict; a bare name that the file assigns from something else (P = dict(...),
    P = np.array(...)) is a local variable, not the params."""
    if isinstance(node, ast.Name) and node.id in local:
        return False
    return bool(_PARAMLIKE.search(ast.unparse(node)))


def _val_paramlike(val) -> bool:
    if isinstance(val, ast.Call) and not ((isinstance(val.func, ast.Attribute) and val.func.attr == "get")
                                          or (isinstance(val.func, ast.Name) and val.func.id == "dict" and len(val.args) == 1 and not val.keywords)):
        return False
    return bool(_PARAMLIKE.search(ast.unparse(val)))


def _scope_locals(fn) -> set:
    """names assigned in this function body (not nested functions) from something that is not params-like."""
    out = set()
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        stack.extend(ast.iter_child_nodes(n))
        tg = []
        if isinstance(n, ast.Assign):
            tg, val = n.targets, n.value
        elif isinstance(n, ast.AnnAssign) and n.value is not None:
            tg, val = [n.target], n.value
        elif isinstance(n, (ast.For, ast.comprehension)):
            tg, val = [n.target], n.iter
        else:
            continue
        if _val_paramlike(val):
            continue
        for t in tg:
            out.update(x.id for x in ast.walk(t) if isinstance(x, ast.Name))
    return out


def _walk_scoped(node, local=frozenset()):
    """yield (node, locals-in-effect) for every node; function scopes add their non-params local assignments."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        local = frozenset(_scope_locals(node)) | (local - {a.arg for a in node.args.args + node.args.kwonlyargs if _PARAMLIKE.search(a.arg)})
    elif isinstance(node, ast.Module):
        local = frozenset(_scope_locals(node))
    yield node, local
    for c in ast.iter_child_nodes(node):
        yield from _walk_scoped(c, local)


def _str_arg(call, i):
    return call.args[i].value if len(call.args) > i and isinstance(call.args[i], ast.Constant) \
        and isinstance(call.args[i].value, str) else None


def scan(root: Path = REPO) -> dict:
    """-> {"params": {key: {"readers": [relfile], "defaults": [json literal]}}, "constants": {"file:NAME": line}}"""
    params, consts, cvals = {}, {}, {}

    def note(key, rel, default=None, has_default=False, scoped=False):
        e = params.setdefault(key, {"readers": set(), "defaults": [], "scoped": set(), "raw": set()})
        e["readers"].add(rel)
        e["scoped" if scoped else "raw"].add(rel)
        if has_default and default not in e["defaults"]:
            e["defaults"].append(default)

    for p in _py_files(root):
        rel = p.relative_to(root).as_posix()
        tree = ast.parse(p.read_text(), filename=rel)
        for st in tree.body:                                   # module-level constants
            tgts = []
            if isinstance(st, ast.Assign):
                tgts, val = [t for t in st.targets if isinstance(t, ast.Name)], st.value
            elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name) and st.value is not None:
                tgts, val = [st.target], st.value
            else:
                continue
            for t in tgts:
                if _CONST_NAME.match(t.id) and _numeric_value(val):
                    consts.setdefault(f"{rel}:{t.id}", st.lineno)
                    cvals.setdefault(f"{rel}:{t.id}", _lit(val))
            if tgts and tgts[0].id == "DEFAULTS" and isinstance(val, ast.Dict):   # kerb_osm.param(P, k) default table
                for k, v in zip(val.keys, val.values):
                    if isinstance(k, ast.Constant) and isinstance(k.value, str):
                        note(k.value, rel, _lit(v), True)
        for n, local in _walk_scoped(tree):
            if rel in NOT_REGION_P:
                local = local | {"P"}
            if isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn)) \
                    and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str) and _plike(n.comparators[0], local):
                note(n.left.value, rel)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in SCOPED_ACCESSORS \
                    and _str_arg(n, 0) is not None:             # RULES-1: the ONE zone-aware read: self.rule("knob", geom, key)
                note(_str_arg(n, 0), rel, scoped=True)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop", "setdefault") \
                    and _str_arg(n, 0) is not None and _plike(n.func.value, local):
                note(_str_arg(n, 0), rel, _lit(n.args[1]) if len(n.args) > 1 else None, len(n.args) > 1)
            elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str) \
                    and _plike(n.value, local):
                note(n.slice.value, rel)
            elif isinstance(n, ast.Call):                      # helper(P, "key") and helper(P)["key"] style
                for i, a in enumerate(n.args[:-1]):
                    if isinstance(a, (ast.Name, ast.Attribute)) and _plike(a, local) \
                            and _str_arg(n, i + 1) is not None:
                        note(_str_arg(n, i + 1), rel)
    return {"params": {k: {"readers": sorted(v["readers"]), "defaults": v["defaults"], "scoped": sorted(v["scoped"]), "raw": sorted(v["raw"])}
                       for k, v in sorted(params.items())},
            "constants": dict(sorted(consts.items())),
            "const_values": dict(sorted(cvals.items()))}


def region_keys(root: Path = REPO) -> dict:
    out = {}
    for f in sorted((root / "compiler/real/regions").glob("*.json")):
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        for k in (d.get("params") or {}) if isinstance(d, dict) else ():
            out.setdefault(k, []).append(f.name)
    return out


def is_adapter(rel: str) -> bool:
    return rel.startswith("compiler/adapters/")


def adapter_name(rel: str) -> str:
    return rel.split("/")[2]


# ---- check ------------------------------------------------------------------------------------------------------------
def all_knobs(reg: dict):
    for k in reg.get("core", []):
        yield None, k
    for a, ks in sorted(reg.get("adapters", {}).items()):
        for k in ks:
            yield a, k


def _type_ok(t, v):
    return v is None or {"int": lambda x: isinstance(x, int) and not isinstance(x, bool), "float": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
                         "bool": lambda x: isinstance(x, bool), "str": lambda x: isinstance(x, str),
                         "list": lambda x: isinstance(x, list), "dict": lambda x: isinstance(x, dict)}[t](v)


def validate_schema(reg: dict) -> list:
    v = []
    if reg.get("schema") != SCHEMA:
        v.append(f"registry schema must be {SCHEMA}")
    seen = set()
    for ad, k in all_knobs(reg):
        kid = k.get("id", "?")
        key = (ad, kid)
        if key in seen:
            v.append(f"duplicate knob id {kid}")
        seen.add(key)
        for f in ("id", "kind", "type", "default", "bounds", "scope", "owner", "doc", "status"):
            if f not in k:
                v.append(f"{kid}: missing field {f}")
        if k.get("kind") not in KINDS or k.get("type") not in TYPES or k.get("status") not in STATUS:
            v.append(f"{kid}: bad kind/type/status")
            continue
        if not k["scope"] or any(s not in SCOPES for s in k["scope"]):
            v.append(f"{kid}: bad scope")
        if not _type_ok(k["type"], k["default"]):
            v.append(f"{kid}: default does not match type {k['type']}")
        b = k["bounds"]
        if b is not None:
            if k["type"] not in ("int", "float") or set(b) != {"min", "max"} or b["min"] > b["max"]:
                v.append(f"{kid}: bad bounds")
            elif k["default"] is not None and not b["min"] <= k["default"] <= b["max"]:
                v.append(f"{kid}: default outside bounds")
        v += _zone_schema(kid, k)
        if k["kind"] == "constant" and not k.get("symbol"):
            v.append(f"{kid}: constant knob needs symbol file:NAME")
        if ad is None and k["id"].startswith("adapter."):
            v.append(f"{kid}: adapter-namespaced id in core section")
    return v


def zone_scopable(k: dict) -> bool:
    return k.get("kind") == "param" and "zone" in k.get("scope", ())


def _zone_schema(kid, k) -> list:
    """RULES-1: a knob a zone rule may set declares how (value schema). Only parameters; scalar int with bounds, or a table of int with item bounds and a closed key list."""
    sc, z = k.get("scope", ()), k.get("zone")
    if "zone" not in sc:
        return [f"{kid}: has a zone section but scope lacks 'zone'"] if z is not None else []
    v = []
    if k.get("kind") != "param":
        return [f"{kid}: only a parameter can be zone-scopable"]
    if k.get("type") not in ("int", "dict"):
        return [f"{kid}: zone-scopable type must be int or dict (table of int), not {k.get('type')}"]
    if not isinstance(z, dict) or set(z) - {"item_bounds", "index", "unscoped_readers"}:
        return [f"{kid}: zone section must be an object with item_bounds/index/unscoped_readers only"]
    ur = z.get("unscoped_readers", {})
    if not (isinstance(ur, dict) and all(isinstance(a, str) and isinstance(b, str) and b for a, b in ur.items())):
        v.append(f"{kid}: unscoped_readers must map a file to a non-empty reason")
    if k["type"] == "int":
        b = k.get("bounds")
        if b is None:
            v.append(f"{kid}: a zone-scopable int knob needs bounds")
        if "item_bounds" in z or "index" in z:
            v.append(f"{kid}: item_bounds/index belong to table knobs")
    else:
        ib, ix = z.get("item_bounds"), z.get("index")
        if not (isinstance(ib, dict) and set(ib) == {"min", "max"} and all(type(x) is int for x in ib.values()) and ib["min"] <= ib["max"]):
            v.append(f"{kid}: a zone-scopable table needs item_bounds {{min,max}} (integers)")
        if not (isinstance(ix, dict) and set(ix) == {"keys"} and isinstance(ix["keys"], list) and ix["keys"] and ix["keys"] == sorted(set(ix["keys"]))
                and all(isinstance(x, str) and INDEX_KEY.match(x) for x in ix["keys"])):
            v.append(f"{kid}: a zone-scopable table needs index.keys, a sorted closed list of keys")
    return v


def check(root: Path = REPO, data: dict | None = None, regions: dict | None = None) -> list:
    """All coverage violations (empty list = pass). `root` is the source tree to scan; `data` the loaded registry files."""
    data = data or load()
    reg, cons, ratchet = data["registry"], data["constants"], data["ratchet"]
    v = []
    if data["pin"] != digest(reg, cons):
        v.append("PIN: registry.json/constants.json do not match registry.pin (run: registry pin --write after review)")
    v += validate_schema(reg)
    sc = scan(root)
    rk = region_keys(root) if regions is None else regions
    core = {k["id"]: k for k in reg.get("core", []) if k.get("kind") == "param"}
    adp = {(a, k["id"]): k for a, ks in reg.get("adapters", {}).items() for k in ks if k.get("kind") == "param"}
    adp_ids = {i for (_, i) in adp}
    for key, info in sc["params"].items():
        core_read = any(not is_adapter(r) for r in info["readers"])
        if core_read and key not in core:
            v.append(f"UNREGISTERED param {key!r} read in {info['readers'][0]} (add a core knob entry)")
        if not core_read:
            ads = {adapter_name(r) for r in info["readers"]}
            if key not in core and not all((a, key) in adp for a in ads):
                v.append(f"UNREGISTERED adapter param {key!r} read in {info['readers'][0]} (add to adapters.<name>)")
    for key, files in rk.items():
        if key not in core and key not in adp_ids:
            v.append(f"UNREGISTERED region-file key {key!r} (in {files[0]})")
    for (a, i) in adp:
        info = sc["params"].get(i)
        if info and any(not is_adapter(r) for r in info["readers"]):
            v.append(f"ENGINE-NEUTRALITY: adapter knob {i!r} ({a}) is read by core code")
    for key, k in list(core.items()) + [(i, k) for (a, i), k in adp.items()]:
        if key not in sc["params"] and k["status"] != "deprecated":
            v.append(f"DEAD knob {key!r}: no reader found in code (mark status deprecated or remove)")
    for key, k in core.items():                                  # RULES-1: every reader of a zone-scopable knob is scoped or declared unscoped
        if zone_scopable(k) and key in sc["params"] and isinstance(k.get("zone"), dict):
            info, ur = sc["params"][key], k["zone"].get("unscoped_readers", {})
            for r in info["raw"]:                               # RULES-3: a raw read beside a scoped one in the SAME file is still a raw read
                if r not in ur:
                    v.append(f"ZONE-SCOPABLE knob {key!r} is read raw in {r} (route it through the scoped accessor .rule() or list the file in zone.unscoped_readers with a reason)")
            for r in ur:
                if r not in info["readers"]:
                    v.append(f"STALE zone.unscoped_readers entry {r!r} for knob {key!r} (no such reader)")
            if not info["scoped"]:
                v.append(f"ZONE-SCOPABLE knob {key!r} has no scoped reader (nothing would apply a rule)")
    # constants
    for ad, k in all_knobs(reg):
        if k.get("kind") != "constant":
            continue
        if ad is not None and not k["id"].startswith(f"adapter.{ad}."):
            v.append(f"{k['id']}: adapter-section knob id must start with adapter.{ad}.")
        if ad is None and is_adapter(k.get("symbol", "").split(":")[0]):
            v.append(f"{k['id']}: constant lives in an adapter file but is registered in core")
        if k.get("symbol") in sc["constants"] and k["default"] is not None and sc["const_values"][k["symbol"]] != k["default"]:
            v.append(f"{k['id']}: registry default {k['default']!r} != in-code value {sc['const_values'][k['symbol']]!r}")
    reg_syms = {k["symbol"]: k for _, k in all_knobs(reg) if k.get("kind") == "constant"}
    exempt, legacy = cons.get("exempt", {}), cons.get("legacy", [])
    if len(set(legacy)) != len(legacy):
        v.append("legacy list has duplicates")
    for sym in sc["constants"]:
        n = sum([sym in reg_syms, sym in exempt, sym in legacy])
        if n == 0:
            v.append(f"UNCLASSIFIED constant {sym} (line {sc['constants'][sym]}): register it as a knob, exempt it with a reason, "
                     f"or (never for new code) it cannot enter the legacy list")
        elif n > 1:
            v.append(f"constant {sym} is classified more than once")
    for sym in list(reg_syms) + list(exempt) + list(legacy):
        if sym not in sc["constants"]:
            v.append(f"STALE classification {sym}: no such tuning constant in code")
    for sym, why in exempt.items():
        if why not in EXEMPT_REASONS:
            v.append(f"exempt {sym}: reason {why!r} not in {EXEMPT_REASONS}")
    n_leg = len([s for s in set(legacy) if s in sc["constants"]])
    rc = ratchet.get("legacy_count")
    if rc is None or n_leg > rc:
        v.append(f"RATCHET: legacy-pending constants {n_leg} > ratchet {rc} (the count may only shrink)")
    elif n_leg < rc:
        v.append(f"RATCHET: legacy-pending constants shrank to {n_leg}; lower ratchet.json from {rc} (it may only decrease)")
    return v
