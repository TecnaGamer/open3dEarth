"""INSTR-5: ONE instruction object per tile (research/places/instr5/DESIGN_NOTES.md section 2). Opt-in
(build_site(..., instr_format=2), which also switches the geometry codec to GEO2); without it build.py is unchanged.

tilewriter owns format-2 assembly and verification. This module owns the site
manifest, bake policy and compatibility entry point for prechecked files.
"""
from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

from . import facades as FC

# Build, streamed cache admission and scan share this inventory.
# Format 1's FC.READER includes the classic descriptor transport.
# Format 2 has one entry point and only accepts Rust output blobs.
SITE_JS = ("tile_worker.mjs", "core_worker.mjs", "core_glue.mjs", "facade_tables.json", "o3e_reader.wasm")
SITE_DIR = "instr"
SUFFIX = ".o3i.br"
DIR = "o"
FORMAT = 2
BAKE = {"v": 1, "max_groups": 24}
BAKE_LEVELS = (0, 1, 2)
REQUIRES = "o3e-tile-o3i@2"
ALLOWED_TYPES = tuple(sorted(set(FC.ALLOWED_TYPES) | {b"GEO2", b"GMAT", b"HGRD"}))
FAC_CRITICAL = FC.CRITICAL_TYPES


class ObjectError(ValueError):
    pass


def bake_entry(level, parts):
    """Merge the gate verdicts for all present parts. Only explicit true counts."""
    fits = bool(parts) and all(part is True for part in parts)
    return {"fits": fits, "layout": 2 if fits and level in BAKE_LEVELS else 0}


def merge(out_dir: Path, fac_dir: Path | None, fac_info: dict | None, geo_dir: Path | None, geo_info: dict | None,
          tables: Path | None, log=print, check=True) -> tuple:
    """-> (info, obj_check report). fac_info {(tx, ty): info} (L2), geo_info {(lvl, x, y): info} -> {(lvl, x, y): {"file", "root", "bytes", "raw",
    "sha256", "fac": bool, "geo": bool}}; writes <out_dir>/<lvl>_<x>_<y>.o3i.br"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    src = {}
    for (tx, ty), v in (fac_info or {}).items():
        src.setdefault((2, tx, ty), {})["fac"] = (Path(fac_dir) / v["file"], v)
    for k, v in (geo_info or {}).items():
        src.setdefault(tuple(k), {})["geo"] = (Path(geo_dir) / v["file"], v)
    from .tilewriter import merge_batch
    with tempfile.TemporaryDirectory(prefix=".obj_", dir=out_dir) as td:
        info, rep = merge_batch(out_dir, Path(td), src, tables, check=check)
    log(f"tile objects (format 2): {len(info)}, {sum(v['bytes'] for v in info.values())} bytes (brotli-11)")
    return info, (rep if check else None)


def site_files(stage: Path, *, budget=None) -> list:
    """Stage independent copies and pin the bytes included in the release."""
    out = []
    for name in SITE_JS:
        data = FC.reader_bytes(name)
        p = Path(stage) / SITE_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if budget:
            budget.check(len(data), path=p.parent)
        if p.write_bytes(data) != len(data):
            raise ObjectError(f"short reader asset write: {name}")
        out.append((f"{SITE_DIR}/{name}", hashlib.sha256(data).hexdigest()))
    return out


def index_block(classes, files: list, facades: bool) -> dict:
    sha = dict(files)
    b = {"format": FORMAT, "worker": f"{SITE_DIR}/tile_worker.mjs", "encoding": "br", "dir": DIR,
         "classes": list(classes), "codec": "o3e-geo2@2 (positions 1 mm, int8 normals, uv 1e-4; FORMAT_V2)",
         "files": sha, "bake": BAKE.copy()}
    if facades:
        b.update(tables=f"{SITE_DIR}/facade_tables.json", tables_sha256=sha[f"{SITE_DIR}/facade_tables.json"],
                 style=FC.STYLE, quant="u16-pos/i8-nrm/f16-uv@1")
    return b
