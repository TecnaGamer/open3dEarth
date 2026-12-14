"""VERIFY-9 M2: the mechanism inventory GENERATED FROM CODE (REVIEW3 M2 structural fix).

Every place under compiler/verify (and the gate `_sculpt_gate` of real/pipeline_real.py) that EMITS a refusal or a violation is an "emission site", found by
an AST scan:
  V  a call of Violation(...)                      (a check's finding)
  R  a statement  refuse(...) / R.refuse(...)      (a decoder refusal)
  X  a statement  raise Name(...)                  (DeltaError, ReleaseRefusal, StaleBaseline, BlockError, OpsError, ...)
  P  a statement  probs.append(...)                (ceilings.check problems -> DELTA_INVALID)
Site id = "<file>:<qualified function>:<kind>:<code>:<n>" (no line numbers: stable under edits; n = order among equal ids).

The registry compiler/tests/verify_sites.json maps every site id to the tests that EXECUTE it (found by running them under instrumentation: `regenerate()`),
or to a WAIVER with a reason. The generic switch `site_off(id)` deletes exactly that emission (the statement becomes `pass`; a Violation is replaced by a
ghost that the verdict drops) by swapping the code of the production function in place, so the production function itself is what is disabled.
The tests (test_verify_v9.Inventory) fail when: a site exists that the registry does not know (new unregistered emission), a registry entry names no site,
a site has neither a detector nor a waiver, or a site's detectors all still pass with that site off (a mechanism no test notices).

    python -m compiler.tests.verify_sites regenerate     (re-trace; keeps existing waivers)
"""
from __future__ import annotations

import ast
import copy
import importlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = Path(__file__).with_name("verify_sites.json")
V = "compiler/verify/"
SOURCES = {                                  # file -> None (all top-level defs) | set of top-level function names
    V + "compare.py": None, V + "laws.py": None, V + "ceilings.py": None, V + "delta.py": None, V + "release.py": None,
    V + "record.py": None, V + "cache.py": None, V + "recipe.py": None, V + "admission.py": None,
    "compiler/real/pipeline_real.py": {"_sculpt_gate"},
}
SKIP_FUNCS = {"refuse"}                      # the raising helper itself is not a site: its callers are


def modname(rel):
    return rel[:-3].replace("/", ".")


class _Scan(ast.NodeVisitor):
    def __init__(self, only):
        self.stack, self.sites, self.only = [], [], only

    def _name(self, f):
        return f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)

    def visit_FunctionDef(self, n):
        if not self.stack and self.only is not None and n.name not in self.only:
            return
        if n.name in SKIP_FUNCS and not self.stack:
            return
        self.stack.append(n.name)
        self.generic_visit(n)
        self.stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, n):
        if self.only is not None and not self.stack:
            return
        if n.name == "ReleaseRefusal":
            return
        self.stack.append(n.name)
        self.generic_visit(n)
        self.stack.pop()

    def add(self, kind, code, node):
        self.sites.append((".".join(self.stack), kind, code, node))

    def visit_Call(self, n):
        nm = self._name(n.func)
        if nm == "Violation" and self.stack:
            a0 = n.args[0] if n.args else None
            self.add("V", a0.value if isinstance(a0, ast.Constant) and isinstance(a0.value, str) else "dyn", n)
        self.generic_visit(n)

    def visit_Expr(self, n):
        c = n.value
        if isinstance(c, ast.Call) and self.stack:
            nm = self._name(c.func)
            if nm == "refuse":
                code = "RELEASE_INVALID"
                for k in c.keywords:
                    if k.arg == "code" and isinstance(k.value, ast.Constant):
                        code = k.value.value
                if len(c.args) >= 3 and isinstance(c.args[2], ast.Constant):
                    code = c.args[2].value
                self.add("R", code, n)
            elif isinstance(c.func, ast.Attribute) and c.func.attr == "append" and isinstance(c.func.value, ast.Name) and c.func.value.id == "probs":
                self.add("P", "problem", n)
        self.generic_visit(n)

    def visit_Raise(self, n):
        if isinstance(n.exc, ast.Call) and self.stack:
            self.add("X", self._name(n.exc.func) or "?", n)
        self.generic_visit(n)


def scan(rel, src=None):
    src = (ROOT / rel).read_text() if src is None else src
    tree = ast.parse(src)
    sc = _Scan(SOURCES[rel])
    sc.visit(tree)
    seen, out = {}, []
    for qual, kind, code, node in sc.sites:
        base = f"{rel}:{qual}:{kind}:{code}"
        seen[base] = seen.get(base, -1) + 1
        out.append((f"{base}:{seen[base]}", node))
    return tree, out


def site_keys(rel, src=None) -> dict:
    """VERIFY-11 M2: site id -> CONTENT key = sha256(file | enclosing function | kind | normalised source of the emission) + "#k" (k = rank among sites of the same
    function with identical text). A waiver is carried only while its key is unchanged, so it cannot slide onto another site when sites are added or renumbered."""
    import hashlib
    _, sites = scan(rel, src)
    seen, out = {}, {}
    for sid, node in sites:
        _, qual, kind = sid.split(":")[:3]
        h = hashlib.sha256("|".join((rel, qual, kind, ast.unparse(node))).encode()).hexdigest()[:16]
        seen[h] = seen.get(h, -1) + 1
        out[sid] = f"{h}#{seen[h]}"
    return out


def all_keys() -> dict:
    out = {}
    for rel in SOURCES:
        out.update(site_keys(rel))
    return out


def carry_waivers(old: dict, keys: dict) -> dict:
    """the waivers of `old` ({id: {reason, kind, key, ...}}) that still describe the SAME site: id exists AND content key unchanged"""
    return {i: w for i, w in old.items() if i in keys and isinstance(w, dict) and w.get("key") == keys[i]}


def inventory() -> list:
    ids = []
    for rel in SOURCES:
        ids += [i for i, _ in scan(rel)[1]]
    return sorted(ids)


# ---- instrumentation / switch ------------------------------------------------------------------------------------------------------------------------
HITS: list = []


def _hit(site, value=None):
    HITS.append(site)
    return value


def _ghost(v):
    import dataclasses
    return dataclasses.replace(v, code="__GHOST__")


class _Rewrite(ast.NodeTransformer):
    """mode 'hit': record every execution of every site; mode 'off': disable the one site `target`"""

    def __init__(self, ids_by_node, mode, target=None):
        self.ids, self.mode, self.target = ids_by_node, mode, target

    def _sid(self, n):
        return self.ids.get(id(n))

    def visit_Call(self, n):
        self.generic_visit(n)
        sid = self._sid(n)
        if sid is None:
            return n
        if self.mode == "hit":
            return ast.copy_location(ast.Call(ast.Name("_o3e_hit", ast.Load()), [ast.Constant(sid), n], []), n)
        if sid == self.target:
            return ast.copy_location(ast.Call(ast.Name("_o3e_ghost", ast.Load()), [n], []), n)
        return n

    def _stmt(self, n):
        sid = self._sid(n)
        if sid is None:
            return n
        if self.mode == "hit":
            h = ast.Expr(ast.Call(ast.Name("_o3e_hit", ast.Load()), [ast.Constant(sid)], []))
            return [ast.copy_location(h, n), n]
        if sid == self.target:
            return ast.copy_location(ast.Pass(), n)
        return n

    visit_Expr = lambda self, n: self._stmt(self.generic_visit(n) or n)
    visit_Raise = lambda self, n: self._stmt(self.generic_visit(n) or n)


class _Swap:
    """swap the code objects of the production functions of ONE source file for the rewritten ones; restore on exit. VERIFY-11 H1: classmethod, staticmethod and
    property members are unwrapped (`__func__`, `fget`); `.swapped` lists the qualified names swapped, and a caller that needs a function swapped checks it
    (a function that could not be swapped is an error, never silently skipped)"""

    def __init__(self, rel, mode, target=None):
        self.rel, self.mode, self.target = rel, mode, target
        self.saved = []
        self.swapped = set()

    def __enter__(self):
        tree, sites = scan(self.rel)
        ids = {id(n): i for i, n in sites}
        # the rewrite works on the SAME nodes the scan numbered (in place)
        tr = _Rewrite(ids, self.mode, self.target).visit(tree)
        ast.fix_missing_locations(tr)
        only = SOURCES[self.rel]
        defs = [d for d in tr.body if isinstance(d, (ast.FunctionDef, ast.ClassDef)) and (only is None or d.name in only)]
        for d in defs:
            if isinstance(d, ast.ClassDef):
                d.decorator_list = []
        mod = importlib.import_module(modname(self.rel))
        mod.__dict__["_o3e_hit"], mod.__dict__["_o3e_ghost"] = _hit, _ghost
        ns = dict(mod.__dict__)
        exec(compile(ast.Module(defs, []), str(ROOT / self.rel), "exec"), ns)
        for d in defs:
            self._copy(getattr(mod, d.name), ns[d.name], d.name)
        return self

    @staticmethod
    def _fn(x):
        """the plain function behind a class member (function | classmethod | staticmethod | property), or None"""
        if isinstance(x, (classmethod, staticmethod)):
            x = x.__func__
        elif isinstance(x, property):
            x = x.fget
        return x if hasattr(x, "__code__") else None

    def _swap_fn(self, o, v, qual):
        if o is not None and v is not None and o.__code__.co_freevars == v.__code__.co_freevars:
            self.saved.append((o, o.__code__))
            o.__code__ = v.__code__
            self.swapped.add(qual)

    def _copy(self, old, new, qual):
        if isinstance(old, type):
            for k, v in vars(new).items():
                o = old.__dict__.get(k)
                if isinstance(v, property) and isinstance(o, property):
                    for part in ("fget", "fset", "fdel"):
                        self._swap_fn(getattr(o, part), getattr(v, part), f"{qual}.{k}") if getattr(o, part) and getattr(v, part) else None
                    continue
                self._swap_fn(self._fn(old.__dict__.get(k)), self._fn(v), f"{qual}.{k}")
        elif hasattr(old, "__code__"):
            self._swap_fn(old, new, qual)

    def __exit__(self, *a):
        for f, c in reversed(self.saved):
            f.__code__ = c
        mod = importlib.import_module(modname(self.rel))
        mod.__dict__.pop("_o3e_hit", None)
        mod.__dict__.pop("_o3e_ghost", None)


def swapped_covers(swapped, qual) -> bool:
    return any(qual == s or qual.startswith(s + ".") for s in swapped)


class site_off:
    """context manager: the emission site `site_id` is deleted from the production code, and ghost violations are dropped from every verdict"""

    def __init__(self, site_id):
        self.sid = site_id
        self.rel = site_id.split(":", 1)[0]

    def __enter__(self):
        from compiler.verify import compare as C
        self.swap = _Swap(self.rel, "off", self.sid).__enter__()
        qual = self.sid.split(":")[1]
        if not swapped_covers(self.swap.swapped, qual):
            self.swap.__exit__()
            raise RuntimeError(f"site_off({self.sid}): the function {qual} could not be swapped, so the site is NOT switched off (never a silent no-op)")
        self.real = C.verify

        def verify(*a, **k):
            v = self.real(*a, **k)
            ghosts = [x for x in v.violations if x.code == "__GHOST__"]
            if ghosts:
                v.violations = [x for x in v.violations if x.code != "__GHOST__"]
                if not v.violations:
                    v.status = "ACCEPT"
            return v
        C.verify = verify
        return self

    def __exit__(self, *a):
        from compiler.verify import compare as C
        C.verify = self.real
        self.swap.__exit__()


class trace_all:
    def __enter__(self):
        self.swaps = [_Swap(rel, "hit").__enter__() for rel in SOURCES]
        return self

    def __exit__(self, *a):
        for s in reversed(self.swaps):
            s.__exit__()


def run_class_level(c):
    """class-level verdicts (H1): set the class up again (only its `setUpVerdicts` hook if it has one)"""
    hook = getattr(c, "setUpVerdicts", None)
    if hook is not None:
        hook()
    else:
        c.tearDownClass()
        c.setUpClass()


# ---- running detectors -----------------------------------------------------------------------------------------------------------------------------------
FRESH = {"compiler.tests.test_terrain3.Toy3"}           # classes whose tests cache a compile: set up again for every site (a cached compile would hide the switch)
TEST_FILES = ["compiler.tests.test_verify", "compiler.tests.test_verify_v3", "compiler.tests.test_verify_v5", "compiler.tests.test_verify_v7",
              "compiler.tests.test_verify_v9", "compiler.tests.test_verify_v11", "compiler.tests.test_terrain3"]
SKIP_CLASSES = {"MechanismOff", "MechanismOffGate", "Inventory"}


def test_classes(files=None):
    out = []
    for f in files or TEST_FILES:
        m = importlib.import_module(f)
        for n, c in vars(m).items():
            if isinstance(c, type) and issubclass(c, unittest.TestCase) and c.__module__ == f and n not in SKIP_CLASSES and not n.endswith("Base"):
                out.append((f, n, c))
    return out


def run_one(cls, name) -> bool:
    res = unittest.TestResult()
    cls(name).run(res)
    return res.wasSuccessful()


def class_level_only(files=None) -> dict:
    """{class: sites executed in its setUpClass}: the cheap half of `regenerate` (no test is run)"""
    out = {}
    with trace_all():
        for f, n, c in test_classes(files):
            HITS.clear()
            c.setUpClass()
            try:
                out[f"{f}.{n}"] = set(HITS)
            finally:
                c.tearDownClass()
    return out


def merge_class_level(files=None):
    """add the class-level detector entries to the existing registry without re-running the tests"""
    reg = json.loads(REGISTRY.read_text())
    for cname, hs in class_level_only(files).items():
        for sid in hs:
            if sid in reg["detectors"] and cname + ".*" not in reg["detectors"][sid]:
                reg["detectors"][sid].append(cname + ".*")
    REGISTRY.write_text(json.dumps(reg, indent=1, sort_keys=True) + "\n")


def regenerate(files=None):
    """re-trace every test of TEST_FILES under instrumentation: site -> [tests that execute it]. VERIFY-11 H1: the verdicts a class computes in `setUpClass` are
    traced too: a site executed there (and by no test of its own) is attributed to the whole class ("<module>.<Class>.*": all its tests are its detectors, and the
    switch-off test sets the class up AGAIN inside `site_off`; a class with a `setUpVerdicts` hook re-runs only that hook)."""
    old = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else {"waivers": {}}
    hits_by, cls_hits = {}, {}
    with trace_all() as tr:
        for f, n, c in test_classes(files):
            HITS.clear()
            c.setUpClass()
            cls_hits[f"{f}.{n}"] = set(HITS)
            try:
                for t in sorted(x for x in dir(c) if x.startswith("test")):
                    HITS.clear()
                    run_one(c, t)
                    for sid in set(HITS):
                        hits_by.setdefault(sid, []).append(f"{f}.{n}.{t}")
            finally:
                c.tearDownClass()
        swapped = {rel: s.swapped for rel, s in zip(SOURCES, tr.swaps)}
    ids = inventory()
    for i in ids:                                                     # a site whose function could not be swapped would be traced as "never executed": refuse
        if not swapped_covers(swapped[i.split(":")[0]], i.split(":")[1]):
            raise RuntimeError(f"trace: the function of site {i} could not be instrumented")
    for cname, hs in cls_hits.items():
        for sid in hs:
            hits_by.setdefault(sid, []).append(cname + ".*")          # executed at class level (a per-test hit elsewhere does not replace it)
    det = {i: hits_by.get(i, [])[:40] for i in ids}
    wv = carry_waivers(old.get("waivers", {}), all_keys())
    REGISTRY.write_text(json.dumps({"detectors": {i: det[i] for i in ids}, "waivers": wv}, indent=1, sort_keys=True) + "\n")
    return det


if __name__ == "__main__":
    if sys.argv[1:] == ["regenerate"]:
        d = regenerate()
        print(len(d), "sites;", sum(1 for v in d.values() if not v), "without a detector")
