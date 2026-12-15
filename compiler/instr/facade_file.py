"""INSTR-2 instruction-file writer for facades from records, with the private-zone gate (research/places/instr2/DESIGN_NOTES.md).

Chunks per L2 tile (128 m, the WEB-2 ownership rule: a building belongs to the tile holding its footprint's
representative point; the whole building comes from that tile):
  FACD  CRITICAL   {"layouts": [o3e-facade-layout@1 ...]} (records codec), sorted by feature id
  BSHL  CRITICAL   the released wall segments and soups of the same buildings, same order (shell.py)
  FMAT  CRITICAL   {"lib": {stone_repeat, uv_scale of the names used}, "b": [{"mats", "roof"?}]} (records codec)
  IDS   ancillary  [[class, source, key] ...] stable ids of the same buildings (records codec; editor use)

WEB-4 (owner 2026-12-14, privacy scope clarified): by default there is NO zone gate (zone=None): the house is a normal
building and only the street address stays out of public text. The privacy gate is then the denylist TEXT rule over every
chunk payload (`deny=`, export_package.FoldedDenylist), run before any byte is written. The zone gate below is opt-in
tooling (pass a Zone):
the zone rule (WEB-1 zone.py: "denylist zone = public massing only"; WEB-1 cut_region):
a building whose released footprint grown by FOOTPRINT_PAD_M meets Z is public massing only, so it may have NO
FACD / BSHL / FMAT / IDS record. Two independent checks, both fail closed and print no geometry:
  1. write gate   (zone_gate): refuses any record whose building footprint (+ pad) meets Z, before any byte is written;
  2. read check   (scan_file): decodes the written file with the reader's own JS code (node), expands every building
                  and refuses if any expanded triangle meets Z (zone.tri_hits, closed triangles) or if any building
                  record lies in Z. write_file writes to a staging name, runs 2 and only then renames into place.
Nothing from the denylist is printed, logged or written; the scan only passes triangles from node to Python.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
from pathlib import Path

import numpy as np

from . import container as K
from . import records as R
from . import shell as S
from .codec import InstrError

TILE = 128.0
FOOTPRINT_PAD_M = 3.0             # = compiler/web/zone.py FOOTPRINT_PAD_M (facade relief, cornices, stoops)
HERE = Path(__file__).resolve().parent
FACADE_TYPES = (b"FACD", b"BSHL", b"FMAT")


class ZoneRefusal(InstrError):
    """A record for a building that must be public massing only (inside the private zone). No coordinates in it."""


# ---- inputs ----------------------------------------------------------------------------------------------------------
def load_truth(truth_dir) -> list:
    """The generator's own per-building inputs (facade_dump.py) -> [{fid, layout, segs, rest_wall, rest_roof, mats,
    roof?}] (float metres)."""
    d = Path(truth_dir)
    doc = json.loads((d / "truth.json").read_text())
    IN = np.fromfile(d / "in.f64", "<f8")
    out, o = [], 0
    for b in doc["buildings"]:
        segs = []
        for s in b["segs"]:
            segs.append(IN[o:o + 9 * s["ntri"]].reshape(-1, 3, 3))
            o += 9 * s["ntri"]
        rw = IN[o:o + 9 * b["nrw"]].reshape(-1, 3, 3)
        o += 9 * b["nrw"]
        rr = IN[o:o + 9 * b["nrr"]].reshape(-1, 3, 3)
        o += 9 * b["nrr"]
        rec = {"fid": b["fid"], "layout": b["layout"], "segs": segs, "rest_wall": rw, "rest_roof": rr, "mats": b["mats"]}
        if b["roof_seen"]:
            rec["roof"] = b["roof"]
        out.append(rec)
    if o != len(IN):
        raise InstrError("truth input stream not consumed")
    return out, {"stone_repeat": doc["stone_repeat"], "uv_scale": doc["uv_scale"]}


def release_footprints(rel_dir, fids=None) -> dict:
    """{feature id: shapely footprint} = union of the released building's projected non-degenerate triangles (the same
    construction as compiler/web/build.footprint, on the release's own meshes)."""
    import sys
    import shapely
    sys.path[:0] = [str(HERE.parents[0] / "adapters")]
    from beamng.release import Release
    rel = Release(Path(rel_dir))
    out = {}
    for vm in rel.visual_meshes():
        if vm["class"] != "building" or (fids is not None and vm["feature_id"] not in fids) or not len(vm["T"]):
            continue
        t = vm["P"][vm["T"]][:, :, :2]
        u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        t = t[np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) > 1e-6]
        if not len(t):
            continue
        ring = np.concatenate([t, t[:, :1]], axis=1)
        fp = shapely.union_all(shapely.polygons(ring)).buffer(0)
        out[vm["feature_id"]] = fp if vm["feature_id"] not in out else shapely.union_all([out[vm["feature_id"]], fp])
    return out


def tile_of(fp) -> tuple:
    p = fp.representative_point()
    return int(np.floor(p.x / TILE)), int(np.floor(p.y / TILE))


# ---- THE privacy rule ------------------------------------------------------------------------------------------------
def private(fp, zone) -> bool:
    """True when the building must be public massing only: its footprint grown by FOOTPRINT_PAD_M meets Z (never without a
    zone: WEB-4 default zone=None)."""
    return zone is not None and (not zone.empty) and fp.buffer(FOOTPRINT_PAD_M).intersects(zone.geom)


class DeniedText(InstrError):
    """A chunk payload holds a denylisted identifier (no matched text in the message)."""


def text_gate(chunks, deny):
    """WEB-4 privacy gate: refuse when any chunk payload contains a denylisted identifier (FoldedDenylist text rule: NFKC +
    case fold, escaped spellings decoded). deny None: nothing to check."""
    if deny is None:
        return
    from ..ops.export_package import FoldedDenylist
    f = FoldedDenylist.of(deny)
    for c in chunks:
        raw = bytes(c["payload"])
        if f.text_denied(raw):
            raise DeniedText("a chunk payload contains a denied identifier")
        if c["type"] != b"BSHL" and f.obj_denied(R.decode_records(raw)):     # records chunks: decoded keys and values too
            raise DeniedText("a chunk payload contains a denied identifier")


def select_public(buildings, fps, zone):
    """-> (buildings that may carry facade records, number held back as public massing). A building without a released
    footprint is held back too (fail closed: it cannot be placed against the zone)."""
    keep, held = [], 0
    for b in buildings:
        fp = fps.get(b["fid"])
        if fp is None or private(fp, zone):
            held += 1
        else:
            keep.append(b)
    return keep, held


def zone_gate(buildings, fps, zone):
    """Write gate: refuse if any record belongs to a building that must be public massing (or has no footprint)."""
    for b in buildings:
        fp = fps.get(b["fid"])
        if fp is None:
            raise ZoneRefusal("facade record for a building without a released footprint")
        if private(fp, zone):
            raise ZoneRefusal("facade record for a building in the private zone (public massing only)")


# ---- chunks ----------------------------------------------------------------------------------------------------------
def build_chunks(buildings, fps, lib, ids=None, q_um=1000, codec=2, zlevel=19) -> list:
    per = {}
    for b in buildings:
        per.setdefault(tile_of(fps[b["fid"]]), []).append(b)
    chunks = []
    for (tx, ty), bs in sorted(per.items()):
        bs = sorted(bs, key=lambda b: b["fid"])
        lay = [b["layout"] for b in bs]
        names = sorted({n for b in bs for n in list(b["mats"].values()) + [b.get("roof")] if n})
        fm = {"lib": {"stone_repeat": lib["stone_repeat"],
                      "uv_scale": {n: lib["uv_scale"][n] for n in sorted(lib["uv_scale"])
                                   if n in names or n.startswith("o3e_v_lib_stone_")}},
              "b": [dict({"mats": b["mats"]}, **({"roof": b["roof"]} if "roof" in b else {})) for b in bs]}
        common = {"level": 2, "x": tx, "y": ty, "codec": codec, "zlevel": zlevel}
        chunks += [dict(common, type=b"FACD", payload=R.encode_records({"layouts": lay})),
                   dict(common, type=b"BSHL", payload=S.encode(bs, (tx, ty), q_um)),
                   dict(common, type=b"FMAT", payload=R.encode_records(fm))]
        if ids is not None:
            chunks.append(dict(common, type=b"IDS ", critical=False,
                               payload=R.encode_records([ids.get(b["fid"], ["building", "", ""]) for b in bs])))
    return chunks


# ---- read-time check: decode with the reader's JS code, scan what it draws ----------------------------------------------
def expand_file_node(path, node="node"):
    """-> iterator of (tile x, tile y, building index, feature id, (k,3,2) float64 xy of every expanded triangle)"""
    js = HERE / "js" / "expand_file.mjs"
    p = subprocess.Popen([node, "--max-old-space-size=6000", str(js), str(path)], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)          # this process's own child: killed on early close
    out, done = p.stdout, False
    try:
        while True:
            h = out.read(4)
            if not h:
                break
            (ln,) = struct.unpack("<I", h)
            meta = json.loads(out.read(ln))
            n = meta["ntri"]
            data = out.read(48 * n)
            if len(data) != 48 * n:
                raise InstrError("node expansion output truncated")
            yield meta["x"], meta["y"], meta["i"], meta["fid"], np.frombuffer(data, "<f8").reshape(n, 3, 2)
        done = True
    finally:
        if not done:
            p.kill()
        out.close()
        err = p.stderr.read().decode("utf-8", "replace").strip()
        p.stderr.close()
        rc = p.wait()
        if done and rc != 0:
            raise InstrError("node expansion failed: " + (err.splitlines()[-1] if err else f"exit {rc}"))


def scan_file(path, zone, fps=None, node="node") -> dict:
    """Read-time check of a written file: refuse (ZoneRefusal) if any expanded facade triangle meets Z, or (with fps)
    if any record's building is private. -> counts."""
    nb = nt = 0
    for _tx, _ty, _i, fid, xy in expand_file_node(path, node):
        nb += 1
        nt += len(xy)
        if zone is None:                       # WEB-4 default: no zone; the decode itself is still checked
            continue
        if fps is not None and (fps.get(fid) is None or private(fps[fid], zone)):
            raise ZoneRefusal("file holds a facade record for a building in the private zone (public massing only)")
        if not zone.empty and zone.tri_hits(xy).any():
            raise ZoneRefusal("an expanded facade triangle meets the private zone")
    return {"buildings": nb, "triangles": nt, "zone_hits": 0}


def write_file(path, chunks, zone=None, fps=None, buildings=None, node="node", force_unsafe_for_test=False,
               deny=None) -> dict:
    """Denylist text gate, (zone gate when a zone is given), staging write, read-time scan, then atomic rename.
    zone None (WEB-4 default): no zone gate and no zone check in the read-time scan. `force_unsafe_for_test` skips ONLY the
    zone write gate (tests use it to show the read check alone catches a private record); the read check is never skipped."""
    text_gate(chunks, deny)
    if zone is not None and not force_unsafe_for_test:
        zone_gate(buildings, fps, zone)
    buf = K.write(chunks)
    path = Path(path)
    stage = path.with_name(path.name + ".staging")
    stage.write_bytes(buf)
    try:
        rep = scan_file(stage, zone, fps, node)
    except Exception:
        stage.unlink(missing_ok=True)
        raise
    os.replace(stage, path)
    rep["bytes"] = len(buf)
    return rep
