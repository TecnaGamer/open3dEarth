"""Terrain layer of an instruction-file site (research/places/terrain2/FORMAT.md section 7). A layer stands beside the buildings:

  terrain/<area>/latest.json            {"build", "manifest_sha256"}, the pin, as for tiles/
  terrain/<area>/<build>/index.json     canonical record: grid, datum, source, accuracy, objects
  terrain/objects/<xx>/<sha256>.o3i     container files. Chunk HPYR = one tile; its level, x and y are its place

One object holds a tile and up to GROUP - 1 levels below it. A tile that is absent although its parent is there means: the
parent is good enough. An object that is listed but cannot be read is an error, never "good enough".

  python -m compiler.instr.terrain_site write SITE AREA HEIGHTS.npy --record RECORD.json --step 200 --tolerance 100
  python -m compiler.instr.terrain_site check SITE AREA [--source HEIGHTS.npy]

HEIGHTS: metres, 2-D, row 0 in the south, column 0 in the west. RECORD: {"grid": {"crs", "east_mm", "north_mm", "spacing_mm"},
"vertical", "source", "evidence"}; the grid places post (0, 0). The Rust program is found in native/target/release or O3E_TERRAIN.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
from pathlib import Path

import numpy as np

from .. import canon
from . import container
from .codec import InstrError

FORMAT, TYPE, GROUP, MAX_K = "o3e-terrain-layer@1", b"HPYR", 3, 8
RECORD = {"grid", "vertical", "source", "evidence"}
GRID = {"crs", "east_mm", "north_mm", "spacing_mm"}
EVIDENCE = ("measured", "surface model", "derived", "invented")


def program():
    return os.environ.get("O3E_TERRAIN") or str(Path(__file__).resolve().parents[2] / "native/target/release/o3e-terrain")


def _pipe(mode, plan, data):
    names = "k", "levels", "roots_x", "roots_y", "step_mm", "finer", "tolerance_mm"
    r = subprocess.run([program(), mode, *(str(plan[n]) for n in names)], input=data, capture_output=True)
    if r.returncode:
        raise InstrError(r.stderr.decode(errors="replace").strip())
    return r.stdout


def _records(data):
    at = 0
    while at < len(data):
        level, x, y, n = struct.unpack_from("<4I", data, at)
        yield (level, x, y), data[at + 16:at + 16 + n]
        at += 16 + n


def _side(plan, axis):
    return (plan[axis] << (plan["k"] + plan["levels"])) + 1


def plan_for(shape, step_mm, tolerance_mm, finer=1):
    """The largest tiles, and as few of them on the first level as the shape allows."""
    ny, nx = (int(n) - 1 for n in shape)
    if min(nx, ny) < 2:
        raise InstrError("terrain: too few heights")
    whole = ((nx | ny) & -(nx | ny)).bit_length() - 1      # both sides divide by 2^whole
    if whole < 1:
        raise InstrError("terrain: each side needs an even number of cells")
    k = min(whole, MAX_K)
    return {"k": k, "levels": whole - k, "roots_x": nx >> whole, "roots_y": ny >> whole,
            "step_mm": int(step_mm), "finer": int(finer), "tolerance_mm": int(tolerance_mm)}


def _object_of(key):
    """The tile that heads the object of a tile."""
    level, x, y = key
    down = level % GROUP
    return level - down, x >> down, y >> down


def _put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    part.replace(path)


def _area(area):
    if not re.fullmatch("[a-z0-9][a-z0-9_-]{0,63}", area):
        raise InstrError("terrain: invalid area name")
    return area


def _check_record(record):
    grid = record.get("grid", {})
    if set(record) != RECORD or set(grid) != GRID or not isinstance(record["source"], dict) \
            or record["evidence"] not in EVIDENCE or not isinstance(record["vertical"], str) or not isinstance(grid["crs"], str) \
            or any(type(grid[n]) is not int for n in GRID - {"crs"}) or grid["spacing_mm"] < 1:
        raise InstrError("terrain: the record must say where the grid is, the datum, the source and the evidence")


def write(site, area, heights_m, record, *, step_mm, tolerance_mm, finer=1) -> dict:
    """Write a layer and return its index. The same input gives the same files."""
    _check_record(record)
    h = np.asarray(heights_m, np.float64)
    if h.ndim != 2 or not np.isfinite(h).all():
        raise InstrError("terrain: heights must be a full grid without holes")
    if np.abs(h).max() * 1000 > (1 << 24) - 1:
        raise InstrError("terrain: height out of range")
    plan = plan_for(h.shape, step_mm, tolerance_mm, finer)
    mm = np.rint(h * 1000).astype("<i4")
    objects, listed = {}, []
    for key, tile in _records(_pipe("write", plan, mm.tobytes())):
        objects.setdefault(_object_of(key), []).append({"type": TYPE, "level": key[0], "x": key[1], "y": key[2], "payload": tile})
    base = Path(site) / "terrain"
    for key, chunks in sorted(objects.items()):
        data = container.write(chunks)
        sha = hashlib.sha256(data).hexdigest()
        _put(base / "objects" / sha[:2] / f"{sha}.o3i", data)
        listed.append([*key, sha, len(data)])
    index = {"format": FORMAT, "plan": plan, **record, "objects": listed}
    data = canon.canonical_bytes(index)
    sha = hashlib.sha256(data).hexdigest()
    _put(base / _area(area) / sha[:16] / "index.json", data)
    _put(base / area / "latest.json", canon.canonical_bytes({"build": sha[:16], "manifest_sha256": sha}))
    return index


def read(site, area):
    """(index, {(level, x, y): tile bytes}), every byte checked against the pin."""
    base = Path(site) / "terrain"
    pin = json.loads((base / _area(area) / "latest.json").read_bytes())
    sha = pin["manifest_sha256"]
    if set(pin) != {"build", "manifest_sha256"} or not re.fullmatch("[0-9a-f]{64}", sha) or pin["build"] != sha[:16]:
        raise InstrError("terrain: pin")
    data = (base / area / pin["build"] / "index.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise InstrError("terrain: the index differs from its pin")
    index = json.loads(data)
    if index.get("format") != FORMAT:
        raise InstrError("terrain: unknown layer format")
    _check_record({n: index.get(n) for n in RECORD})
    tiles = {}
    for level, x, y, sha, size in index["objects"]:
        if not re.fullmatch("[0-9a-f]{64}", sha):
            raise InstrError("terrain: object name")
        data = (base / "objects" / sha[:2] / f"{sha}.o3i").read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise InstrError("terrain: the object differs from the index")
        for c in container.read(data, {TYPE})["chunks"]:
            key = c["level"], c["x"], c["y"]
            if not c["known"] or key in tiles or _object_of(key) != (level, x, y):
                raise InstrError("terrain: a tile in the wrong object")
            tiles[key] = c["payload"]
    return index, tiles


def surface(index, tiles):
    """The drawn ground in millimetres at every post of the finest grid."""
    data = b"".join(struct.pack("<4I", *key, len(t)) + t for key, t in sorted(tiles.items()))
    plan = index["plan"]
    h = np.frombuffer(_pipe("draw", plan, data), "<i4")
    return h.reshape(_side(plan, "roots_y"), _side(plan, "roots_x"))


def check(site, area, source_m=None):
    index, tiles = read(site, area)
    h, plan = surface(index, tiles), index["plan"]
    area_km2 = (h.shape[0] - 1) * (h.shape[1] - 1) * (index["grid"]["spacing_mm"] / 1e6) ** 2
    files = Path(site) / "terrain" / area / hashlib.sha256(canon.canonical_bytes(index)).hexdigest()[:16] / "index.json"
    size = sum(o[4] for o in index["objects"]) + files.stat().st_size
    out = {"tiles": len(tiles), "objects": len(index["objects"]), "bytes": size, "kb_per_km2": round(size / 1000 / area_km2, 2),
           "tolerance_mm": plan["tolerance_mm"]}
    if source_m is not None:
        d = np.abs(h - np.rint(np.asarray(source_m, np.float64) * 1000))
        out.update(worst_mm=int(d.max()), rms_mm=round(float(np.sqrt((d ** 2).mean())), 1))
        if d.max() > plan["tolerance_mm"] + 1:
            raise InstrError(f"terrain: {d.max():.0f} mm from the source")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    sub = p.add_subparsers(dest="mode", required=True)
    w, c = sub.add_parser("write"), sub.add_parser("check")
    for q in (w, c):
        q.add_argument("site", type=Path)
        q.add_argument("area")
    w.add_argument("heights", type=Path)
    w.add_argument("--record", type=Path, required=True)
    w.add_argument("--step", type=int, required=True)
    w.add_argument("--finer", type=int, default=1)
    w.add_argument("--tolerance", type=int, required=True)
    c.add_argument("--source", type=Path)
    a = p.parse_args(argv)
    if a.mode == "write":
        write(a.site, a.area, np.load(a.heights), json.loads(a.record.read_bytes()), step_mm=a.step, tolerance_mm=a.tolerance,
              finer=a.finer)
        print(json.dumps(check(a.site, a.area, np.load(a.heights))))
    else:
        print(json.dumps(check(a.site, a.area, None if a.source is None else np.load(a.source))))


if __name__ == "__main__":
    main()
