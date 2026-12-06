"""Code identity of a product generator = digest of its static import closure inside the `compiler` package (INT-3b F6).

ONE mechanism: starting from the generator package's own modules, follow every import (module level or lazy, absolute
`compiler.x` or relative) that resolves to a file of the `compiler` package, transitively; the identity is the digest of
(module name, file bytes) over the whole closure. A change to ANY module whose code can run on the generator's behalf
(geodesy, coordinates, canon, source loaders, ...) re-keys the product's action and makes a release STALE. Third-party
libraries are not part of this closure (they are part of the runtime identity recorded elsewhere). Over-approximation
(a module imported but unused) only costs a re-run; it can never reuse a stale artifact."""
from __future__ import annotations

import ast
from pathlib import Path

from .. import canon

PKG_ROOT = Path(__file__).resolve().parents[1]          # .../compiler
PKG = PKG_ROOT.name


def read_bytes(p) -> bytes:                              # the single read point (tests patch it)
    return Path(p).read_bytes()


def _module_file(name: str):
    """Dotted module name (starting with `compiler`) -> file of the package, or None."""
    parts = name.split(".")
    if parts[0] != PKG:
        return None
    base = PKG_ROOT.joinpath(*parts[1:])
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    return None


def _name_of(path: Path) -> str:
    rel = path.relative_to(PKG_ROOT).with_suffix("")
    parts = [PKG] + list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imports(path: Path, src: bytes):
    me = _name_of(path)
    pkg = me if path.name == "__init__.py" else me.rpartition(".")[0]
    out = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                up = pkg.split(".")
                up = up[:len(up) - (node.level - 1)]
                base = ".".join(up + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            out.add(base)
            out.update(f"{base}.{a.name}" for a in node.names)       # `from . import x` may name a submodule
    return out


def closure(roots) -> dict:
    """{module name: file} of the import closure of `roots` (files of the package)."""
    todo, seen = [Path(r).resolve() for r in roots], {}
    while todo:
        p = todo.pop()
        n = _name_of(p)
        if n in seen:
            continue
        seen[n] = p
        for imp in _imports(p, read_bytes(p)):
            # every ancestor package's __init__ runs on import as well
            parts = imp.split(".")
            for i in range(1, len(parts) + 1):
                f = _module_file(".".join(parts[:i]))
                if f is not None and _name_of(f) not in seen:
                    todo.append(f)
    return seen


def closure_digest(roots, extra=None) -> str:
    c = closure(roots)
    files = [[n, canon.digest_bytes(read_bytes(p))] for n, p in sorted(c.items())]
    return canon.digest_obj({"files": files, "extra": extra})
