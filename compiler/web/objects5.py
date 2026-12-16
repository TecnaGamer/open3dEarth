"""INSTR-5: ONE instruction object per tile (research/places/instr5/DESIGN_NOTES.md section 2). Opt-in
(build_site(..., instr_format=2), which also switches the geometry codec to GEO2); without it build.py is unchanged.

Authority: the INSTR-3 facade objects and the INSTR-4/5 geometry objects are written and identity-checked exactly as
before (facade_check + quant_check, geom_check); this module only MERGES their chunks, byte for byte, into one O3I
container per tile o/<lvl>_<x>_<y>.o3i.br (one fetch, one brotli frame, one root digest) and replaces the two objects.
Checks (fail closed, ObjectError):
  1. every source chunk is keyed to the tile and appears in the merged container with the same type, key, criticality
     and byte-identical payload; nothing else is in it;
  2. the merged objects, decoded by the reader's own tile worker code (obj_check.mjs -> tile_worker.decodeTileObject),
     give byte-identical meshes to the separate objects the identity checks accepted.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from ..instr import container as K
from . import facades as FC
from . import geoms as GM

SITE_JS = ("tile_worker.mjs", "o3i_read.mjs", "reader_hook.mjs", "o3i_facade.mjs", "facade_expand.mjs", "facade_quant.mjs",
           "geo2_decode.mjs", "geom_decode.mjs", "geom_l0.mjs", "facade_tables.json")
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


def _key_of(lvl, x, y):
    return f"{lvl}_{x}_{y}"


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
    tmp = Path(tempfile.mkdtemp(prefix=".obj_", dir=out_dir.parent))
    info, pairs, manifest, rep = {}, [], [], None
    try:
        dec = []
        for k, parts in sorted(src.items()):
            for part, (p, _) in sorted(parts.items()):
                dec.append((p, tmp / f"{_key_of(*k)}.{part}.o3i"))
        try:
            FC.brotli(dec, "decompress")
        except FC.FacadeError as e:
            raise ObjectError(str(e)) from None
        known = frozenset(ALLOWED_TYPES)
        for k, parts in sorted(src.items()):
            chunks, want = [], set()
            for part in sorted(parts):
                buf = (tmp / f"{_key_of(*k)}.{part}.o3i").read_bytes()
                t = K.read(buf, known)
                if t["root"].hex() != parts[part][1]["root"]:
                    raise ObjectError(f"{_key_of(*k)}: the {part} object is not the checked one")
                for c in t["chunks"]:
                    if (c["level"], c["x"], c["y"]) != k:
                        raise ObjectError(f"{_key_of(*k)}: a {part} chunk keyed to another tile")
                    if part == "fac" and c["type"] in (b"GEOM", b"GEO2", b"GMAT", b"HGRD") or \
                            part == "geo" and c["type"] in FC.ALLOWED_TYPES:
                        raise ObjectError(f"{_key_of(*k)}: chunk {c['type']!r} in the wrong source object")
                    crit = bool(c["flags"] & K.CRITICAL)
                    chunks.append({"type": c["type"], "level": c["level"], "x": c["x"], "y": c["y"],
                                   "payload": bytes(c["payload"]), "critical": crit})
                    want.add((c["type"], c["level"], c["x"], c["y"], crit, hashlib.sha256(bytes(c["payload"])).digest()))
            buf = K.write(chunks)
            t = K.read(buf, known)
            got = {(c["type"], c["level"], c["x"], c["y"], bool(c["flags"] & K.CRITICAL),
                    hashlib.sha256(bytes(c["payload"])).digest()) for c in t["chunks"]}
            if got != want or len(t["chunks"]) != len(want):
                raise ObjectError(f"{_key_of(*k)}: merged chunks differ from the source chunks")
            raw = tmp / f"{_key_of(*k)}.o3i"
            raw.write_bytes(buf)
            dst = out_dir / f"{_key_of(*k)}{SUFFIX}"
            pairs.append((raw, dst))
            info[k] = {"file": dst.name, "root": t["root"].hex(), "raw": len(buf), "fac": "fac" in parts, "geo": "geo" in parts}
            info[k]["frame_fits"] = [v.get("frame_fits") for _, v in parts.values()]
            manifest.append({"file": str(dst), "root": t["root"].hex(),
                             "fac": {"file": str(parts["fac"][0]), "origin": parts["fac"][1]["origin"]} if "fac" in parts else None,
                             "geo": {"file": str(parts["geo"][0])} if "geo" in parts else None})
        try:
            FC.brotli(pairs, "compress")
        except FC.FacadeError as e:
            raise ObjectError(str(e)) from None
        for v in info.values():
            data = (out_dir / v["file"]).read_bytes()
            v["bytes"], v["sha256"] = len(data), hashlib.sha256(data).hexdigest()
        if check:
            mp = tmp / "manifest.json"
            mp.write_text(json.dumps({"tables": str(tables) if tables else None,
                                      "tables_sha256": hashlib.sha256(Path(tables).read_bytes()).hexdigest() if tables else None,
                                      "objects": manifest}))
            r = FC.node_run("obj_check.mjs", [mp])
            try:
                rep = json.loads(r.stdout)
            except ValueError:
                raise ObjectError("merged object check failed to run: " + (r.stderr.strip().splitlines() or ["?"])[-1]) from None
            if r.returncode != 0 or not rep.get("pass"):
                raise ObjectError("merged objects do not decode like the checked objects: " + "; ".join(rep.get("problems", [])[:5]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log(f"tile objects (format 2): {len(info)}, {sum(v['bytes'] for v in info.values())} bytes (brotli-11)")
    return info, (rep if check else None)


def site_files(stage: Path) -> list:
    out = []
    for name in SITE_JS:
        data = (GM.JS / name).read_bytes()
        p = Path(stage) / SITE_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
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
