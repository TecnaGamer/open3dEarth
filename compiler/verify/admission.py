"""VERIFY-3 V4: the ONE statement of which code decides an admission, and its digest (DESIGN.md section 4).

ENTRYPOINTS is the single list. It names (a) the verifier itself (release model, laws, comparison, record, report, cache, recipe, cli) and (b) the module of
every DeltaProducer that exists or is planned (PRODUCER_MODULES: the stage that owns the change declares the Delta). The mechanism digest is the digest of the
STATIC IMPORT CLOSURE of those files (`real/code_closure.py`: module level and lazy imports, absolute and relative, transitively inside `compiler`) plus the
runtime identity of the third-party libraries the decoders use. It replaces the V2 hash of the verify package source: a change to ANY module the verdict can
execute (canon, product_formats, coordinates, the writers imported for round trips, a producer, `rules/isolation.py`) changes it, structurally, with no hand list.
Over-approximation only costs a re-verification; it can never reuse a stale verdict. `lint()` is the test-time guard for the one thing a closure cannot see:
a producer or a law that lives OUTSIDE the closure (an unregistered producer)."""
from __future__ import annotations

import ast
from pathlib import Path

from .. import canon
from ..real import code_closure as cc

PKG = Path(__file__).resolve().parents[1]                        # .../compiler

VERIFIER_MODULES = ("verify/ceilings.py", "verify/release.py", "verify/delta.py", "verify/laws.py", "verify/compare.py", "verify/record.py", "verify/report.py",
                    "verify/cache.py", "verify/recipe.py", "verify/cli.py", "verify/admission.py")
# producer name (a key of delta.CEILINGS) -> the module that owns the change and declares the Delta. Planned ports (V5/V6) are listed NOW so that editing them
# already changes the mechanism digest and so that registering a producer without a module fails the lint.
PRODUCER_MODULES = {"terrain.sculpt": "ops/sculpt.py", "rules": "rules/isolation.py", "none": None, "test": None}
ENTRYPOINTS = tuple(sorted(set(VERIFIER_MODULES) | {m for m in PRODUCER_MODULES.values() if m}))


def entry_paths():
    return [PKG / e for e in ENTRYPOINTS]


def runtime_identity() -> dict:
    import sys
    out = {"python": sys.version.split()[0]}
    for lib in ("numpy", "pyarrow", "shapely"):
        try:
            out[lib] = __import__(lib).__version__
        except Exception:                                         # noqa: BLE001
            out[lib] = "absent"
    return out


def closure_modules() -> dict:
    return cc.closure(entry_paths())


def mechanism_digest() -> str:
    return cc.closure_digest(entry_paths(), extra=runtime_identity())


def producer_closure_digest(name: str) -> str:
    """the structural import-closure digest of ONE producer's module (what Delta.producer.closure_digest must equal): editing the producer or anything it
    imports changes it. Producers without a module (none, test) have no closure."""
    mod = PRODUCER_MODULES.get(name)
    if not mod:
        raise KeyError(f"producer {name!r} has no module")
    return cc.closure_digest([PKG / mod])


# ---- lint (test-time) -------------------------------------------------------------------------------------------------------------------
_REGISTERING_BASES = {"DeltaProducer", "Law"}


def lint(scan_root=None) -> list:
    """-> list of problems (empty = clean):
      * a class deriving from DeltaProducer or Law, or an assignment into DECODERS / LAWS / CEILINGS, in a module OUTSIDE the closure of ENTRYPOINTS
      * a CEILINGS producer name with no PRODUCER_MODULES entry, or an entry naming a missing file
      * a producer module that imports the verifier's decoders / comparison (anti-tautology: a producer never sees a release)"""
    problems = []
    clos = {Path(p).resolve() for p in closure_modules().values()}
    from .delta import CEILINGS
    for name in CEILINGS:
        if name not in PRODUCER_MODULES:
            problems.append(f"producer {name!r} has a ceiling but no PRODUCER_MODULES entry")
    for name, mod in PRODUCER_MODULES.items():
        if mod and not (PKG / mod).is_file():
            problems.append(f"producer {name!r}: module {mod} does not exist")
    root = Path(scan_root) if scan_root else PKG
    for f in sorted(root.rglob("*.py")):
        if "tests" in f.relative_to(root).parts or "__pycache__" in f.parts:
            continue
        try:
            tree = ast.parse(f.read_bytes())
        except SyntaxError as e:
            problems.append(f"{f}: unparsable ({e})")
            continue
        registers = False
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases = {getattr(b, "id", getattr(b, "attr", None)) for b in node.bases}
                if bases & _REGISTERING_BASES:
                    registers = True
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                tg = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in tg:
                    n = t.value.id if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) else getattr(t, "id", None)
                    if n in ("DECODERS", "LAWS", "CEILINGS"):
                        registers = True
        if registers and f.resolve() not in clos:
            problems.append(f"{f.relative_to(root)} registers a producer / law / decoder but is outside the closure of ENTRYPOINTS (unregistered)")
    for name, mod in PRODUCER_MODULES.items():
        if not mod or not (PKG / mod).is_file():
            continue
        for node in ast.walk(ast.parse((PKG / mod).read_bytes())):
            names = []
            if isinstance(node, ast.ImportFrom):
                names = [(node.module or "") + "." + a.name for a in node.names] + [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for n in names:
                if any(n.endswith(x) or (x + ".") in n for x in ("verify.release", "verify.compare", "verify.cache")) and "verify" in n:
                    problems.append(f"producer module {mod} imports the verifier's release/compare machinery ({n})")
    return problems
