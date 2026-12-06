"""ONE authority for release-directory integrity (REV-2, M3-R-01/M3-R-02).

The release manifest is authoritative: manifest["products"] (the admitted product set) plus the bound ledger
(manifest["identity"]["ledger"], file ledger.json) is the exact set of files a release consists of, besides
manifest.json itself. check_release() verifies, fail-closed and collecting every problem:
  - every bound file exists as a regular file, and its size and sha256 equal the manifest binding;
  - no file or directory exists in the release directory that is neither bound nor manifest.json (unbound/extra);
  - a manifest that declares an identity (ledger) must declare an admissible product set (compiler.build);
  - a malformed manifest/binding is a problem, never silently skipped.
Used by `compiler validate` (validate/artifacts.py) and by delivery pack/unpack (delivery.py). Nothing else may
keep a private product list."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

MANIFEST = "manifest.json"
LEDGER = "ledger.json"


class ReleaseIntegrityError(ValueError):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


def _entry_problem(name, p):
    if not isinstance(p, dict) or not isinstance(p.get("digest"), str) or type(p.get("size")) is not int:
        return f"{name}: malformed manifest binding"
    return None


def bound_files(manifest) -> dict:
    """name -> {digest,size} for every file the manifest binds (products + ledger snapshot). Raises on malformed."""
    problems = []
    if not isinstance(manifest, dict):
        raise ReleaseIntegrityError(["manifest is not a JSON object"])
    prods = manifest.get("products")
    if not isinstance(prods, dict) or not prods:
        raise ReleaseIntegrityError(["manifest.products missing, empty or not an object"])
    out = {}
    for n, p in prods.items():
        if not isinstance(n, str) or "/" in n or "\\" in n or n in ("", ".", "..", MANIFEST, LEDGER):
            problems.append(f"{n!r}: illegal product name")
            continue
        bad = _entry_problem(n, p)
        if bad:
            problems.append(bad)
        else:
            out[n] = p
    ident = manifest.get("identity")
    if ident is not None and not isinstance(ident, dict):
        problems.append("manifest.identity is not an object")
    elif isinstance(ident, dict) and "ledger" in ident:
        led = ident["ledger"]
        bad = _entry_problem(LEDGER, led)
        if bad:
            problems.append(bad)
        else:
            out[LEDGER] = led
            from .build import admissible_product_sets      # lazy: build imports heavier modules
            if frozenset(prods) not in admissible_product_sets():
                problems.append(f"manifest product set {sorted(prods)} is not an admissible set for a ledger-bound release")
    problems += _derived_binding_problems(manifest, prods)
    if problems:
        raise ReleaseIntegrityError(problems)
    return out


def _derived_binding_problems(manifest, prods) -> list:
    """INT-3b F5: manifest config.derived_products and the bound product set must agree, group by group: a derived
    group is bound iff the manifest config enables it (an omitted binding would let an enabled product vanish; an
    unenabled one has no identity). Applies wherever bound_files() does (validate, delivery pack/unpack)."""
    from .build import DERIVED_PRODUCT_GROUPS            # lazy: build imports heavier modules
    cfg = manifest.get("config")
    if cfg is not None and not isinstance(cfg, dict):
        return ["manifest.config is not an object"]
    dp = (cfg or {}).get("derived_products")
    if dp is not None and not isinstance(dp, dict):
        return ["manifest.config.derived_products is not an object"]
    dp = dp or {}
    out = [f"config.derived_products.{k}: unknown derived product" for k in sorted(set(dp) - set(DERIVED_PRODUCT_GROUPS))]
    for key, files in DERIVED_PRODUCT_GROUPS.items():
        bound = [f in prods for f in files]
        if key in dp and not isinstance(dp[key], dict):
            out.append(f"config.derived_products.{key} is not an object")
        if (key in dp) != all(bound) or any(bound) != all(bound):
            out.append(f"derived product {key}: config enables it = {key in dp}, manifest binds {sorted(f for f in files if f in prods)} "
                       f"of {list(files)}")
    return out


def sha256_and_size(p: Path):
    h, n = hashlib.sha256(), 0
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
            n += len(chunk)
    return "sha256:" + h.hexdigest(), n


def check_release(rel) -> dict:
    """-> {"manifest": dict, "manifest_digest": str, "files": {name: digest}} (files = every bound file) or raises
    ReleaseIntegrityError listing every problem."""
    rel = Path(rel)
    try:
        mb = (rel / MANIFEST).read_bytes()
        manifest = json.loads(mb)
    except (OSError, ValueError) as e:
        raise ReleaseIntegrityError([f"manifest unreadable: {e}"]) from None
    bound = bound_files(manifest)
    problems, files = [], {}
    for name, want in sorted(bound.items()):
        fp = rel / name
        if fp.is_symlink() or not fp.is_file():
            problems.append(f"{name}: missing")
            continue
        try:
            d, n = sha256_and_size(fp)
        except OSError as e:
            problems.append(f"{name}: unreadable ({e})")
            continue
        files[name] = d
        if d != want["digest"] or n != want["size"]:
            problems.append(f"{name}: digest/size {d}/{n} != manifest {want['digest']}/{want['size']}")
    try:
        present = sorted(q.name for q in rel.iterdir())
    except OSError as e:
        raise ReleaseIntegrityError(problems + [f"release unreadable: {e}"]) from None
    for n in present:
        if n != MANIFEST and n not in bound:
            problems.append(f"{n}: not bound by the manifest (unknown extra file)")
    if problems:
        raise ReleaseIntegrityError(problems)
    return {"manifest": manifest, "manifest_digest": "sha256:" + hashlib.sha256(mb).hexdigest(), "files": files}
