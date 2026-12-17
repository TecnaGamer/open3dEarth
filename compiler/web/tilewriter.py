"""Format-2 objects for an exclusive output stage. One tile in, two independent JS checks.

The facade input is the checked record (including Brotli data) produced by chunks.py
or facades.Plan. Geometry is supplied in geoms.Plan's level frame. Only the caller
keeps the site index. A failed batch yields no records, so discard its stage on error.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from ..instr import container as K
from ..instr.codec import InstrError
from . import facades as FC, geoms as GM, objects5 as O5, scan


@dataclass
class Tile:
    key: tuple[int, int, int]
    mats: dict | None = None       # material -> [(absolute level positions, N8, UV, triangles)]
    hgrd: tuple | None = None      # encoded L0 grid and truth meshes
    facade: dict | None = None
    baked_step: float = 0.0


def _name(key):
    lvl, x, y = key
    if lvl not in GM.CELL or any(type(v) is not int for v in key):
        raise O5.ObjectError("invalid tile key")
    return f"{lvl}_{x}_{y}"


def _brotli(pairs, mode):
    if pairs:
        try:
            FC.brotli(pairs, mode)
        except FC.FacadeError as e:
            raise O5.ObjectError(str(e)) from None


def _read(buf):
    try:
        return K.read(buf, frozenset(O5.ALLOWED_TYPES))
    except InstrError as e:
        raise O5.ObjectError(str(e)) from None


def _chunks(key, part, path, record):
    buf = path.read_bytes()
    t = _read(buf)
    if t["root"].hex() != record["root"] or len(buf) != record.get("raw", len(buf)):
        raise O5.ObjectError(f"{key}: the {part} object is not the checked one")
    allowed = FC.ALLOWED_TYPES if part == "fac" else (b"GMAT", b"GEO2", b"HGRD")
    chunks = []
    for c in t["chunks"]:
        if (c["level"], c["x"], c["y"]) != key:
            raise O5.ObjectError(f"{key}: a {part} chunk keyed to another tile")
        if c["type"] not in allowed:
            raise O5.ObjectError(f"{key}: chunk {c['type']!r} in the wrong source object")
        critical = bool(c["flags"] & K.CRITICAL)
        if critical != (c["type"] != b"IDS "):
            raise O5.ObjectError(f"{key}: wrong criticality for {c['type']!r}")
        chunks.append(dict(type=c["type"], level=key[0], x=key[1], y=key[2],
                           payload=c["payload"], critical=critical))
    types = {c["type"] for c in chunks}
    if part == "fac":
        if key[0] != 2 or not types.issuperset(FC.CRITICAL_TYPES):
            raise O5.ObjectError(f"{key}: invalid facade chunk set")
    elif not types or (b"GEO2" in types) != (b"GMAT" in types) or (b"HGRD" in types and key[0] != 0):
        raise O5.ObjectError(f"{key}: invalid geometry chunk set")
    return chunks


def _assemble(key, parts, tmp):
    """Preserve every checked source chunk, including ancillary IDS, exactly once."""
    chunks = [c for part, (path, record) in parts.items() for c in _chunks(key, part, path, record)]
    want = {c["type"]: (c["critical"], c["payload"]) for c in chunks}
    buf = K.write(chunks)
    t = _read(buf)
    got = {c["type"]: (bool(c["flags"] & K.CRITICAL), c.get("payload")) for c in t["chunks"]}
    if got != want or len(t["chunks"]) != len(chunks) or any(
            (c["level"], c["x"], c["y"]) != key for c in t["chunks"]):
        raise O5.ObjectError(f"{key}: merged chunks differ from the source chunks")
    raw = tmp / f"{_name(key)}.o3i"
    raw.write_bytes(buf)
    return raw, {"file": raw.name + ".br", "root": t["root"].hex(), "raw": len(buf),
                 "fac": "fac" in parts, "geo": "geo" in parts,
                 "frame_fits": [v.get("frame_fits") for _, v in parts.values()]}


def _check(manifest, tables, tmp):
    mp = tmp / "objects.json"
    mp.write_text(json.dumps({"tables": str(tables) if tables else None,
                              "tables_sha256": hashlib.sha256(Path(tables).read_bytes()).hexdigest() if tables else None,
                              "objects": manifest}))
    r = FC.node_run("obj_check.mjs", [mp])
    try:
        rep = json.loads(r.stdout)
    except ValueError:
        raise O5.ObjectError("merged object check failed to run: " + (r.stderr.strip().splitlines() or ["?"])[-1]) from None
    if r.returncode != 0 or not rep.get("pass") or rep["totals"]["objects"] != len(manifest):
        raise O5.ObjectError("merged objects do not decode like the checked objects: " + "; ".join(rep.get("problems", [])[:5]))
    return rep


def merge_batch(out_dir, tmp, sources, tables, *, check=True, measure_geometry=False):
    """Shared finalization for freshly encoded tiles and objects5.merge's prechecked files."""
    dec = []
    for key, parts in sources.items():
        for part, (path, record) in parts.items():
            # Placement stays on the facade part. The oracle and merged chunks
            # use the original local records, including their original origin.
            if part == "fac" and record.get("frame") is not None:
                try:
                    scan.check_facade_frame(_name(key), record["frame"])
                except scan.ScanError as e:
                    raise O5.ObjectError(str(e)) from e
            if path.suffix == ".br":
                raw = tmp / f"{_name(key)}.{part}.o3i"
                dec.append((path, raw))
                parts[part] = raw, record
    _brotli(dec, "decompress")
    info, pairs, manifest = {}, [], []
    for key, parts in sources.items():
        raw, v = _assemble(key, parts, tmp)
        info[key] = v
        dst = tmp / v["file"]
        pairs.append((raw, dst))
        # Fells reports standalone geometry sizes. City callers need only the raw oracle reference.
        if measure_geometry and v["geo"] and v["fac"]:
            geo = parts["geo"][0]
            pairs.append((geo, geo.with_suffix(".o3i.br")))
        manifest.append({"file": str(dst), "root": v["root"],
                         "fac": {"file": str(parts["fac"][0]), "origin": parts["fac"][1]["origin"]} if v["fac"] else None,
                         "geo": {"file": str(parts["geo"][0])} if v["geo"] else None})
    _brotli(pairs, "compress")
    rep = _check(manifest, tables, tmp) if check else None
    for key, v in info.items():
        dst = tmp / v["file"]
        data = dst.read_bytes()
        v.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if measure_geometry and v["geo"]:
            path, geo = sources[key]["geo"]
            geo["bytes"] = path.with_suffix(".o3i.br").stat().st_size if v["fac"] else len(data)
    for v in info.values():
        (tmp / v["file"]).replace(out_dir / v["file"])
    return info, rep


def _accumulate(totals, batch):
    for k, v in batch.items():
        totals[k] = max(totals.get(k, 0), v) if k.startswith("max_") else totals.get(k, 0) + v


class Writer:
    def __init__(self, out_dir, deny=None, *, max_tiles=16, max_raw_bytes=64 << 20, measure_geometry=False, budget=None):
        from ..ops.export_package import FoldedDenylist
        if max_tiles < 1 or max_raw_bytes < 1:
            raise ValueError("batch limits must be positive")
        self.budget = budget
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.fd = FoldedDenylist.of(deny) if deny is not None else None
        self.max_tiles, self.max_raw_bytes = max_tiles, max_raw_bytes
        self.measure_geometry = measure_geometry
        self.geo_totals, self.obj_totals = {}, {}

    def write_tile(self, tile):
        """One checked record with per-part placement and GPU metadata, or None for an empty cell."""
        return dict(self.write_tiles([tile])).get(tile.key)

    def _stage(self, tile, tmp, parts, manifest):
        name = _name(tile.key)
        size = 0
        if tile.facade is not None:
            fac = tile.facade.copy()
            data = fac.pop("data")
            if len(data) != fac["bytes"] or hashlib.sha256(data).hexdigest() != fac["sha256"]:
                raise O5.ObjectError(f"{name}: facade digest or size mismatch")
            src = tmp / f"{name}.fac.o3i.br"
            if self.budget:
                self.budget.check(len(data), path=tmp)
            src.write_bytes(data)
            parts["fac"] = src, fac
            size += fac["raw"]
        if tile.mats or tile.hgrd is not None:
            if tile.hgrd is not None and tile.key[0] != 0:
                raise O5.ObjectError("HGRD requires L0")
            raw = tmp / f"{name}.geo.o3i"
            geo, row = GM.prepare_geometry(raw, tile.key, tile.mats, tile.hgrd, tile.baked_step, self.fd, 2,
                                           budget=self.budget)
            parts["geo"] = raw, geo
            manifest.append(row)
            size += geo["raw"] + Path(row["truth"]).stat().st_size
        return size

    def write_tiles(self, tiles):
        """Consume unique keys lazily. Flush on either threshold, including the tile that crosses it."""
        tiles = iter(tiles)
        while True:
            with tempfile.TemporaryDirectory(prefix=".tiles_", dir=self.out_dir) as td:
                tmp = Path(td)
                sources, manifest, size = {}, [], 0
                for tile in tiles:
                    if tile.key in sources or (self.out_dir / (_name(tile.key) + O5.SUFFIX)).exists():
                        raise O5.ObjectError(f"duplicate tile {tile.key}")
                    parts = {}
                    size += self._stage(tile, tmp, parts, manifest)
                    if parts:
                        sources[tile.key] = parts
                    if len(sources) >= self.max_tiles or size >= self.max_raw_bytes:
                        break
                if not sources:
                    return
                # Source files are already charged. Allow for decompressed facades,
                # merged raw, Brotli output and manifests (including short streams).
                batch = nullcontext()
                if self.budget:
                    need = 4 * size + len(json.dumps(manifest)) + (64 << 10) * len(sources)
                    batch = self.budget.stitch_batch(tmp, need)
                with batch:
                    if manifest:
                        geo = {key: p["geo"][1] for key, p in sources.items() if "geo" in p}
                        rep = GM.check_geometry(manifest, tmp, geo)
                    tables = GM.JS / "facade_tables.json" if any("fac" in p for p in sources.values()) else None
                    info, obj = merge_batch(self.out_dir, tmp, sources, tables, measure_geometry=self.measure_geometry)
                if manifest:
                    _accumulate(self.geo_totals, rep["totals"])
                _accumulate(self.obj_totals, obj["totals"])
            for key, v in info.items():
                for part in ("fac", "geo"):
                    v[part] = sources[key][part][1] if part in sources[key] else None
                yield key, v
