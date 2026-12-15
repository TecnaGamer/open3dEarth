"""WEB-2 chunk engine (research/places/web2/DESIGN_NOTES.md part B; PLAN M2): one region box -> a grid of chunks, each built
with the EXISTING pipeline (compile-region, adapter build) one at a time, converted to owned tile geometry, intermediates
deleted, then stitched into one browser site.

ONE ownership rule (all in the region's local frame R, the frame the tiles use):
  * cores: the region split by lines of the global 128 m L2 grid of R (outer cores open to infinity), half-open [a, b);
  * a released building belongs to the chunk whose core holds the representative point of its footprint (whole building);
  * an adapter triangle of a non-ground material within FOOTPRINT_PAD_M of a building footprint belongs to that building's
    owner; every other triangle (ground, markings, trees, furniture) and every non-building release triangle belongs to the
    chunk whose core holds its centroid.
  * a chunk is compiled on its core grown by the halo (UTM box, clipped to the region box), so every owned building lies
    inside its own compile box; `convert` refuses (counts) an owned building that touches an inner chunk-box edge.
Nothing in compiler/real or the adapter is changed: chunk regions are ordinary region JSONs whose raster inputs are window
crops (new files + sidecars, values unchanged). Those crops are new products for the product-scoped terms registry, so the
compile runs in a clean `git archive HEAD` copy whose registry gets LOCAL-PROOF product records (the repository registry is
untouched; a real city build needs the registry decision listed in the design notes)."""
from __future__ import annotations

import hashlib
import json
import math
import os
import pickle
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

from . import build as WB
from .dae_read import read_visual
from .zone import FOOTPRINT_PAD_M

GRID_M = 128.0
REPO = Path(__file__).resolve().parents[2]
RASTER_INPUTS = ("dtm", "lidar_surface")
HEAVY = ["flock", "-w", "3000", "/tmp/o3e-heavy.lock", "nice", "-n", "19", "timeout", "5400", "prlimit",
         "--as=8000000000", "env", "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2"]
NON_BUILDING = WB.EDGE_GROUND_PREFIX + ("o3e_v_tree", "o3e_v_bark", "o3e_v_ofu_")


class ChunkError(ValueError):
    pass


# ---- frames ------------------------------------------------------------------------------------------------------------
def region_frame(region: dict):
    from ..real import pipeline_real as PR
    conv = PR.make_converter(region)
    return conv, PR.region_frame(region, conv)


def frame_map(fc, fr):
    """chunk local metres -> region local metres: p_r = p_c @ M.T + t (exact rigid map through ECEF)"""
    from ..coordinates import Q
    Bc, Br = np.asarray(fc.basis, np.float64), np.asarray(fr.basis, np.float64)
    d = np.array([a - b for a, b in zip(fc.origin_q, fr.origin_q)], np.float64) * Q
    return Br @ Bc.T, Br @ d


def utm_affine(region: dict):
    """-> (A, b) with local = A @ utm + b (UTM metres -> region local x, y; near-affine over a city, error checked)"""
    conv, fr = region_frame(region)
    bb = np.asarray(region["bbox_mm"], np.float64) / 1000.0
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    P = np.array([[cx, cy, 0], [cx + 1000, cy, 0], [cx, cy + 1000, 0]], np.float64)
    L = fr.ecef_q_to_local(conv.to_ecef_q(P))[:, :2]
    A = np.column_stack([(L[1] - L[0]) / 1000, (L[2] - L[0]) / 1000])
    b = L[0] - A @ P[0, :2]
    corners = np.array([[bb[0], bb[1], 0], [bb[2], bb[3], 0], [bb[0], bb[3], 0], [bb[2], bb[1], 0]])
    err = np.abs(fr.ecef_q_to_local(conv.to_ecef_q(corners))[:, :2] - (corners[:, :2] @ A.T + b)).max()
    if err > 0.05:
        raise ChunkError("UTM -> local is not affine within 5 cm over the region")
    return A, b


# ---- grid --------------------------------------------------------------------------------------------------------------
def plan_grid(region: dict, nx: int, ny: int, halo_m: float) -> list:
    """-> [{"name", "core": [x0, y0, x1, y1] local metres (+-inf outside), "box_mm": UTM mm box}]"""
    import shapely
    A, b = utm_affine(region)
    bb = np.asarray(region["bbox_mm"], np.float64) / 1000.0
    rp = shapely.Polygon(np.array([[bb[0], bb[1]], [bb[2], bb[1]], [bb[2], bb[3]], [bb[0], bb[3]]]) @ A.T + b)
    x0, y0, x1, y1 = rp.bounds

    def splits(lo, hi, n):
        out = []
        for i in range(1, n):
            s = round((lo + (hi - lo) * i / n) / GRID_M) * GRID_M
            if not (lo < s < hi) or (out and s <= out[-1]):
                raise ChunkError("grid too fine for the region on the 128 m L2 grid")
            out.append(float(s))
        return [-math.inf] + out + [math.inf]

    xs, ys = splits(x0, x1, nx), splits(y0, y1, ny)
    Ainv = np.linalg.inv(A)
    chunks = []
    for j in range(ny):
        for i in range(nx):
            core = [xs[i], ys[j], xs[i + 1], ys[j + 1]]
            cp = rp.intersection(shapely.box(max(core[0], x0 - 1), max(core[1], y0 - 1), min(core[2], x1 + 1),
                                             min(core[3], y1 + 1)))
            u = (np.asarray(cp.exterior.coords) - b) @ Ainv.T
            lo, hi = u.min(axis=0) - halo_m, u.max(axis=0) + halo_m
            box = [max(int(region["bbox_mm"][0]), int(math.floor(lo[0])) * 1000),
                   max(int(region["bbox_mm"][1]), int(math.floor(lo[1])) * 1000),
                   min(int(region["bbox_mm"][2]), int(math.ceil(hi[0])) * 1000),
                   min(int(region["bbox_mm"][3]), int(math.ceil(hi[1])) * 1000)]
            chunks.append({"name": f"c{i}{j}", "i": i, "j": j, "core": core, "box_mm": box})
    return chunks


def snap_edges(region: dict, chunks: list, data_root: Path, max_m: int = 16) -> list:
    """move every inner box edge OUTWARD (more halo, never less) by 0..max_m whole metres to the position that cuts the
    fewest OSM buildings (ties: the smallest move). Reason (LOCAL-MEASURED, Fells 2x2): a box edge through a row of
    buildings made compile-region refuse a chunk with DOUBLE_OWNERSHIP of two clipped building walls; the cut itself is
    the compiler's region-edge behaviour, so the engine avoids cuts instead of changing it."""
    import shapely
    from ..real import sources
    from ..real.sources_no import load_osm
    bb = [v / 1000.0 for v in region["bbox_mm"]]
    inp = sources.open_input("osm", region["inputs"]["osm"], str(data_root))
    osm, _ = load_osm(inp, bb, region["crs_epsg"])
    tree = shapely.STRtree([b.geom for b in osm["building"]])

    def cuts(axis, v, lo, hi):
        line = shapely.LineString([(v, lo), (v, hi)] if axis == 0 else [(lo, v), (hi, v)])
        return len(tree.query(line, predicate="intersects"))

    out = []
    for c in chunks:
        b = [v / 1000.0 for v in c["box_mm"]]
        for side, axis, sign in ((0, 0, -1), (1, 1, -1), (2, 0, 1), (3, 1, 1)):
            if b[side] == bb[side]:
                continue                                        # region edge: the single build cuts here too
            lo, hi = (b[1], b[3]) if axis == 0 else (b[0], b[2])
            # the terrain field is a 2 m grid anchored at the box's SW corner (terrain.build_field): keep every edge on the
            # region's own grid (even metres from the region's SW corner), or the chunk's terrain differs from the single
            # build's and compile-region refused a chunk (DOUBLE_OWNERSHIP building/terrain flat, LOCAL-MEASURED)
            ok = [m for m in range(max_m + 2) if round(b[side] + sign * m - bb[axis]) % 2 == 0]
            best = min(ok, key=lambda m: (cuts(axis, b[side] + sign * m, lo, hi), m))
            nv = b[side] + sign * best
            b[side] = max(nv, bb[side]) if sign < 0 else min(nv, bb[side])
        out.append(dict(c, box_mm=[int(round(v * 1000)) for v in b]))
    return out


def in_core(core, xy) -> np.ndarray:
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    return (xy[:, 0] >= core[0]) & (xy[:, 0] < core[2]) & (xy[:, 1] >= core[1]) & (xy[:, 1] < core[3])


def owner_of(chunks, xy) -> np.ndarray:
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    out = np.full(len(xy), -1)
    for k, c in enumerate(chunks):
        out[in_core(c["core"], xy)] = k
    if (out < 0).any():
        raise ChunkError("a point is in no core")
    return out


# ---- chunk region JSON (raster window crops) -----------------------------------------------------------------------------
def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def crop_raster(src: Path, box_mm, dst: Path) -> str:
    """window crop (values, CRS label, pixel grid unchanged) to the UTM box; -> sha256 hex. Deterministic bytes (tested)."""
    import rasterio
    from rasterio.windows import from_bounds
    x0, y0, x1, y1 = (v / 1000.0 for v in box_mm)
    with rasterio.open(src) as ds:
        win = from_bounds(x0, y0, x1, y1, ds.transform)
        c, r, w, h = (win.col_off, win.row_off, win.width, win.height)
        if any(abs(v - round(v)) > 1e-6 for v in (c, r, w, h)):
            raise ChunkError("chunk box is not on the raster's pixel grid")
        from rasterio.windows import Window
        win = Window(int(round(c)), int(round(r)), int(round(w)), int(round(h)))
        data = ds.read(1, window=win)
        prof = dict(ds.profile)
        prof.update(width=win.width, height=win.height, transform=ds.window_transform(win))
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    with rasterio.open(tmp, "w", **prof) as out:
        out.write(data, 1)
    os.replace(tmp, dst)
    return sha256_file(dst)


def chunk_region(region: dict, chunk: dict, data_root: Path, rel_dir: str) -> tuple:
    """-> (chunk region dict, [(source_id, sha256, parent sha256)]) ; crops go to <data_root>/<rel_dir>/<chunk>/"""
    r = json.loads(json.dumps(region))
    r["bbox_mm"] = list(chunk["box_mm"])
    r.pop("viewer", None)
    if list(chunk["box_mm"]) == list(region["bbox_mm"]):
        return r, []
    products = []
    for name in RASTER_INPUTS:
        spec = r["inputs"][name]
        src = data_root / spec["path"]
        dst_rel = f"{rel_dir}/{chunk['name']}/{name}.tif"
        sha = crop_raster(src, chunk["box_mm"], data_root / dst_rel)
        side = json.loads((src.parent / (src.name + ".provenance.json")).read_text())
        parent = side["sha256"]
        side.update(sha256=sha, bytes=(data_root / dst_rel).stat().st_size, file=f"{name}.tif", producer="web2-chunk-crop@1",
                    task="WEB-2", code_digest="sha256:" + sha256_file(Path(__file__)),
                    note=f"window crop of {parent} to chunk box {chunk['box_mm']} (mm); values, CRS label and pixel grid "
                         "unchanged; " + side.get("note", ""))
        (data_root / (dst_rel + ".provenance.json")).write_text(json.dumps(side, indent=1, sort_keys=True) + "\n")
        spec["path"] = dst_rel
        if "sha256" in spec:
            spec["sha256"] = sha
        spec["declaration"] = dict(spec["declaration"], sha256=sha,
                                   basis="WEB-2 window crop of the region's declared raster to the chunk box; values "
                                         "unchanged. " + spec["declaration"].get("basis", ""))
        products.append((spec["source_id"], sha, parent))
    if "shore_obs" in r["inputs"]:
        products.append(chunk_shore_obs(r, chunk, data_root, rel_dir))
    chunk_osm(region, r, chunk, data_root, rel_dir)
    return r, products


def chunk_osm(region: dict, r: dict, chunk: dict, data_root: Path, rel_dir: str) -> int:
    """the OSM input without the buildings that cross an INNER edge of the chunk box. Those buildings lie in the halo (never
    owned by this chunk); clipped at an arbitrary box edge they made compile-region refuse chunks with DOUBLE_OWNERSHIP
    (LOCAL-MEASURED, Fells 2x2: building/building steep and building/terrain flat). Region edges are left as they are (the
    single build clips there too). -> number of building elements dropped."""
    import shapely
    from ..real import sources
    from ..real.sources_no import load_osm
    bb = [v / 1000.0 for v in region["bbox_mm"]]
    b = [v / 1000.0 for v in chunk["box_mm"]]
    edges = [shapely.LineString(e) for e, inner in zip(
        [[(b[0], b[1]), (b[2], b[1])], [(b[2], b[1]), (b[2], b[3])], [(b[2], b[3]), (b[0], b[3])], [(b[0], b[3]), (b[0], b[1])]],
        [b[1] > bb[1], b[2] < bb[2], b[3] < bb[3], b[0] > bb[0]]) if inner]
    if not edges:
        return 0
    edge = shapely.MultiLineString(edges)
    inp = sources.open_input("osm", region["inputs"]["osm"], str(data_root))
    osm, _ = load_osm(inp, bb, region["crs_epsg"])
    drop = {rec.key for rec in osm["building"] if rec.geom.intersects(edge)}
    src = data_root / region["inputs"]["osm"]["path"]
    doc = json.loads(src.read_bytes())
    doc["elements"] = [e for e in doc["elements"] if f"{e['type']}/{e['id']}" not in drop or "building" not in (e.get("tags") or {})]
    dst_rel = f"{rel_dir}/{chunk['name']}/overpass.json"
    dst = data_root / dst_rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(doc, sort_keys=True) + "\n")
    sha = sha256_file(dst)
    side = json.loads((src.parent / (src.name + ".provenance.json")).read_text())
    side.update(sha256=sha, bytes=dst.stat().st_size, task="WEB-2",
                note=f"WEB-2 chunk extract: {len(drop)} building elements crossing an inner chunk-box edge removed; "
                     "everything else unchanged")
    (data_root / (dst_rel + ".provenance.json")).write_text(json.dumps(side, indent=1, sort_keys=True) + "\n")
    r["inputs"]["osm"] = dict(r["inputs"]["osm"], path=dst_rel)
    if "sha256" in r["inputs"]["osm"]:
        r["inputs"]["osm"]["sha256"] = sha
    return len(drop)


def chunk_shore_obs(r: dict, chunk: dict, data_root: Path, rel_dir: str) -> tuple:
    """shore_obs is measured ON the region DEM grid (shore_surface.corrected_dtm refuses another grid) and names accepted
    piers that must have an OSM polygon in the box. Per chunk: the same cells re-indexed to the chunk DEM grid (cells
    outside dropped), accepted piers with no polygon in the chunk box marked not accepted (reason outside_chunk)."""
    from ..real import shore_surface as SS
    spec = r["inputs"]["shore_obs"]
    src = data_root / spec["path"]
    doc = json.loads(src.read_text())
    g = doc["grid"]
    bx = chunk["box_mm"]
    if (bx[0] - g["x0_mm"]) % g["res_mm"] or (g["y1_mm"] - bx[3]) % g["res_mm"]:
        raise ChunkError("chunk box is not on the shore_obs grid")
    dc, dr = (bx[0] - g["x0_mm"]) // g["res_mm"], (g["y1_mm"] - bx[3]) // g["res_mm"]
    cols, rows = (bx[2] - bx[0]) // g["res_mm"], (bx[3] - bx[1]) // g["res_mm"]

    def reindex(cells):
        out = []
        for c in cells:
            cc, rr = c[0] - dc, c[1] - dr
            if 0 <= cc < cols and 0 <= rr < rows:
                out.append([cc, rr] + list(c[2:]))
        return out

    doc["grid"] = {"cols": cols, "res_mm": g["res_mm"], "rows": rows, "x0_mm": bx[0], "y1_mm": bx[3]}
    doc["band"]["cells"] = reindex(doc["band"]["cells"])
    osm = data_root / r["inputs"]["osm"]["path"]
    have = {k for k, geom, _, _ in SS.osm_piers(osm, [v / 1000.0 for v in bx], r["crs_epsg"]) if geom is not None}
    for p in doc["piers"]:
        if "cells" in p:
            p["cells"] = reindex(p["cells"])
        if p.get("accepted") and p["key"] not in have:
            p.update(accepted=False, reason="outside_chunk", rule="outside_chunk")
    doc["subset"] = f"WEB-2 chunk {chunk['name']} of: {doc.get('subset', '')}"
    dst_rel = f"{rel_dir}/{chunk['name']}/shore_obs.json"
    dst = data_root / dst_rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(doc, sort_keys=True) + "\n")
    sha = sha256_file(dst)
    side = json.loads((src.parent / (src.name + ".provenance.json")).read_text())
    parent = side["sha256"]
    side.update(sha256=sha, bytes=dst.stat().st_size, file="shore_obs.json", producer="web2-chunk-reindex@1", task="WEB-2",
                note=f"cells of {parent} re-indexed to the chunk DEM grid; piers without a polygon in the chunk box not "
                     "accepted; values unchanged")
    (data_root / (dst_rel + ".provenance.json")).write_text(json.dumps(side, indent=1, sort_keys=True) + "\n")
    spec["path"] = dst_rel
    for k in ("sha256",):
        if k in spec:
            spec[k] = sha
    if "declaration" in spec:
        spec["declaration"] = dict(spec["declaration"], sha256=sha)
    return (spec["source_id"], sha, parent)


def scratch_repo(work: Path, products: list) -> Path:
    """clean `git archive HEAD` copy; its terms registry gets LOCAL-PROOF product records for the chunk crops"""
    repo = work / "repo"
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir(parents=True)
    arch = subprocess.run(["git", "-C", str(REPO), "archive", "HEAD"], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(repo)], input=arch, check=True)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout
    reg_p = repo / "compiler/terms/registry.json"
    reg = json.loads(reg_p.read_text())
    for src, sha, parent in products:
        recs = [r for r in reg["records"] if src in r["sources"] and "products" in r]
        if len(recs) != 1:
            raise ChunkError("no single product-scoped terms record for a cropped source")
        if any(p["sha256"] == parent for p in recs[0]["products"]) and not any(
                p["sha256"] == sha for p in recs[0]["products"]):
            recs[0]["products"].append({
                "source_id": src, "sha256": sha, "label": "DEDUCED",
                "product": f"LOCAL-PROOF (WEB-2 chunk engine, not reviewed): window crop of product {parent}",
                "basis": "DEDUCED: a window crop with unchanged values carries the terms of the listed parent product."})
        elif not any(p["sha256"] == parent for p in recs[0]["products"]):
            raise ChunkError("the parent raster of a crop is not a listed product")
    reg_p.write_text(json.dumps(reg, indent=1) + "\n")
    (repo / "WEB2_SCRATCH.txt").write_text(f"git archive of {head.strip()} + LOCAL-PROOF registry products\n")
    return repo


# ---- per-chunk route (the adapter needs one; it decides cameras/spawn only in the chunk-safe flag set) -----------------
def make_route(rel_dir: Path, region: dict, core, out: Path) -> Path:
    import importlib
    import sys
    if str(REPO / "compiler/adapters") not in sys.path:          # the adapter is imported as `beamng` (run.py does the same)
        sys.path.insert(0, str(REPO / "compiler/adapters"))
    RT = importlib.import_module("beamng.route")
    from .. import product_formats as pf
    conv, fr = region_frame(region)
    feats = pf.read_features(rel_dir)
    cl = RT.centerlines(feats, fr)
    cand = []
    for k, v in sorted(cl.items()):
        xy = v["xyz"][:, :2]
        ln = float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum())
        if ln >= 80 and v["deck_permille"] == 0:
            cand.append((-ln, k))
    for _, k in sorted(cand):
        for seg in ([k],):
            spec = {"level_route_id": "web2_chunk", "segments": seg, "junction_gap_m": 20.0, "trim_m": [4.0, 4.0],
                    "lane_offset_m": 1.5, "cameras": [0.02, 0.06, 0.1, 0.22, 0.34, 0.46, 0.58, 0.7, 0.82, 0.94]}
            try:
                RT.resolve(spec, cl)
            except RT.RouteError:
                continue
            out.write_text(json.dumps(spec, indent=1) + "\n")
            return out
    raise ChunkError("no usable route segment in the chunk")


# ---- conversion of one chunk build to owned geometry --------------------------------------------------------------------
def _bkey(cls, ext):
    return f"{cls}|{ext}"


def convert(chunks, k, region, creg, rel_dir: Path, build_dir: Path, texdir: Path) -> dict:
    """-> owned geometry of chunk k in the region frame (see module docstring)"""
    import shapely
    import shapely.affinity
    from .. import product_formats as pf
    core = chunks[k]["core"]
    _, fr = region_frame(region)
    _, fc = region_frame(creg)
    M, t = frame_map(fc, fr)
    A, b = utm_affine(region)
    bx = np.asarray(creg["bbox_mm"], np.float64) / 1000.0
    box_local = shapely.Polygon(np.array([[bx[0], bx[1]], [bx[2], bx[1]], [bx[2], bx[3]], [bx[0], bx[3]]]) @ A.T + b)
    rb = np.asarray(region["bbox_mm"], np.float64) / 1000.0
    inner_edges = shapely.MultiLineString([e for e, inner in zip(
        [[(bx[0], bx[1]), (bx[2], bx[1])], [(bx[2], bx[1]), (bx[2], bx[3])], [(bx[2], bx[3]), (bx[0], bx[3])],
         [(bx[0], bx[3]), (bx[0], bx[1])]],
        [bx[1] > rb[1], bx[2] < rb[2], bx[3] < rb[3], bx[0] > rb[0]]) if inner])
    inner_edges = shapely.affinity.affine_transform(inner_edges, [A[0, 0], A[0, 1], A[1, 0], A[1, 1], b[0], b[1]]) \
        if not inner_edges.is_empty else inner_edges

    def tr(p):
        return p @ M.T + t

    rel = WB.read_release(rel_dir)
    feats, fps, fp_owner, clipped = [], [], [], 0
    for cls, mat, pos, tris in rel["features"]:
        pos = tr(pos)
        if cls == "building":
            fp = WB.footprint(pos, tris)
            if fp is None:
                continue
            rp = fp.representative_point()
            o = int(owner_of(chunks, [[rp.x, rp.y]])[0])
            fps.append(fp)
            fp_owner.append(o)
            if o == k:
                if not inner_edges.is_empty and fp.distance(inner_edges) < 0.5:
                    clipped += 1
                feats.append((cls, mat, pos, tris))
            continue
        cen = pos[tris].mean(axis=1)[:, :2]
        used, tt = WB._keep_tris(pos, tris, in_core(core, cen))
        if used is not None:
            feats.append((cls, mat, pos[used], tt))
    tree = shapely.STRtree(fps) if fps else None
    fp_owner = np.asarray(fp_owner)
    # adapter look
    pkg = build_dir / "package"
    lvl = [p for p in (pkg / "levels").iterdir() if p.is_dir()][0]
    amats = WB._json(lvl / "art/o3e/main.materials.json")
    tiles = sorted(WB._ndjson(lvl / "main/MissionGroup/O3E_Tiles/items.level.json"), key=lambda x: x["name"])
    l2, used_mats, kept, dropped = {}, set(), 0, 0
    for tl in tiles:
        off = np.asarray(tl["position"], np.float64)
        dae = (pkg / tl["shapeName"].lstrip("/")).resolve()
        if not dae.is_relative_to(pkg.resolve()):
            raise ChunkError("tile reference outside the package")
        for mat, parts in sorted(read_visual(dae).items()):
            for pos, nrm, uv, idx in parts:
                pos = tr(pos + off)
                nrm = nrm @ M.T
                tris = idx.reshape(-1, 3)
                cen = pos[tris].mean(axis=1)[:, :2]
                own = in_core(core, cen)
                if tree is not None and not mat.startswith(NON_BUILDING):
                    pi, bi = tree.query_nearest(shapely.points(cen), max_distance=FOOTPRINT_PAD_M, all_matches=False)
                    own[pi] = fp_owner[bi] == k
                kept += int(own.sum())
                dropped += int((~own).sum())
                if not own.any():
                    continue
                cells = np.floor(cen[own] / GRID_M).astype(np.int64)
                sub = tris[own]
                for key in sorted({tuple(c) for c in cells.tolist()}):
                    sel = (cells[:, 0] == key[0]) & (cells[:, 1] == key[1])
                    u, tt = WB._keep_tris(pos, sub, sel)
                    l2.setdefault(key, []).append((mat, pos[u], nrm[u], uv[u], tt.ravel()))
                    used_mats.add(mat)
    # textures: content-addressed copies; material stages point at them (pkg := texdir)
    mats = {}
    for name in sorted(used_mats):
        m = json.loads(json.dumps(amats[name]))
        st = m["Stages"][0]
        for key in WB.MAP_KEYS:
            if key in st:
                src = (pkg / st[key].lstrip("/")).resolve()
                if not src.is_relative_to(pkg.resolve()) or not src.is_file():
                    raise ChunkError("texture reference outside the package")
                h = sha256_file(src)
                dst = texdir / f"{h}{src.suffix}"
                if not dst.exists():
                    texdir.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dst)
                st[key] = f"/{dst.name}"
        mats[name] = m
    # feature records for the count comparison (stable identity = class + external key; geometry in ECEF quanta)
    recs = {"building": {}, "area": {}, "tree": {}, "line": {}}
    for f in pf.read_features(rel_dir):
        ext = "|".join(f"{s}:{x}" for s, x in f["external_keys"])
        q = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        loc = fr.ecef_q_to_local(q) if len(q) else np.zeros((0, 3))
        tri = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        geo = hashlib.sha256(q.tobytes() + tri.tobytes()).hexdigest()[:16]
        if f["class"] == "building":
            fp = WB.footprint(loc, tri) if len(tri) else None
            if fp is None:
                continue
            rp = fp.representative_point()
            if owner_of(chunks, [[rp.x, rp.y]])[0] == k:
                recs["building"].setdefault(ext, []).append(geo)
        elif f["class"] == "tree":
            c = loc.mean(axis=0)[:2]
            if in_core(core, c)[0]:
                recs["tree"].setdefault(ext, []).append(geo)
        elif len(tri):
            tx = loc[tri][:, :, :2]
            cen = tx.mean(axis=1)
            sel = in_core(core, cen)
            if sel.any():
                u, v = tx[sel, 1] - tx[sel, 0], tx[sel, 2] - tx[sel, 0]
                a = float(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]).sum() / 2)
                recs["area"].setdefault(_bkey(f["class"], ext), 0.0)
                recs["area"][_bkey(f["class"], ext)] += a
        else:
            seg = loc[:, :2]
            mid = (seg[1:] + seg[:-1]) / 2
            ln = np.linalg.norm(np.diff(seg, axis=0), axis=1)
            sel = in_core(core, mid)
            if sel.any():
                recs["line"].setdefault(_bkey(f["class"], ext), 0.0)
                recs["line"][_bkey(f["class"], ext)] += float(ln[sel].sum())
    report = WB._json(build_dir / "build_report.json")
    return {"chunk": chunks[k]["name"], "features": feats, "materials": rel["materials"], "l2": l2, "amats": mats,
            "recs": recs, "daylight": report.get("daylight"), "kept_tris": kept, "dropped_tris": dropped,
            "owned_buildings_clipped": clipped, "open_only": WB.scan.open_only_problems(report, None)}


# ---- the whole run -------------------------------------------------------------------------------------------------------
def run_cmd(cmd, cwd, log_path, env_extra=None):
    env = dict(os.environ, **(env_extra or {}))
    t0 = time.time()
    with open(log_path, "w") as lf:
        r = subprocess.run(cmd, cwd=cwd, stdout=lf, stderr=subprocess.STDOUT, env=env)
    if r.returncode != 0:
        raise ChunkError(f"step failed ({r.returncode}): see {log_path}")
    return round(time.time() - t0, 1)


def build_run(region_path, nx, ny, halo_m, work, data_root, py, flags, keep=False, log=print) -> dict:
    """compile + build + convert every chunk one at a time; intermediates deleted after conversion"""
    region = json.loads(Path(region_path).read_text())
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    chunks = snap_edges(region, plan_grid(region, nx, ny, halo_m), Path(data_root))
    rel_inputs = Path(work).resolve().relative_to(Path(data_root).resolve()).as_posix() + "/inputs"
    cregs, products = [], []
    for c in chunks:
        cr, pr = chunk_region(region, c, Path(data_root), rel_inputs)
        cregs.append(cr)
        products += pr
    repo = scratch_repo(work, products)
    tmp = work / "tmp"
    tmp.mkdir(exist_ok=True)
    env = {"O3E_TEST_TMP": str(tmp), "TMPDIR": str(tmp)}
    timing = {}
    for k, (c, cr) in enumerate(zip(chunks, cregs)):
        cd = work / c["name"]
        reuse = (cd / "region.json").is_file() and json.loads((cd / "region.json").read_text()) == cr and \
            (cd / "compile/releases").is_dir() and '"status": "OK"' in (cd / "compile.log").read_text()
        if not reuse:                                     # resume: a finished compile of the same chunk region is kept
            if cd.exists():
                shutil.rmtree(cd)
            cd.mkdir()
            (cd / "region.json").write_text(json.dumps(cr, indent=1) + "\n")
            tc = run_cmd(HEAVY + [py, "-I", "-B", "compiler", "compile-region", "--region", str(cd / "region.json"),
                                  "--out", str(cd / "compile")], repo, cd / "compile.log", env)
        else:
            tc = json.loads((cd / "compile.log").read_text().strip().splitlines()[-1]).get("wall_s")
            shutil.rmtree(cd / "build", ignore_errors=True)
        rels = sorted((cd / "compile/releases").iterdir())
        if len(rels) != 1:
            raise ChunkError("expected one release per chunk")
        route = make_route(rels[0], cr, c["core"], cd / "route.json")
        tb = run_cmd(HEAVY + [py, "-I", "-B", "compiler/adapters/beamng/run.py", "build", "--release", str(rels[0]),
                              "--out", str(cd / "build"), "--route", str(route)] + chunk_flags(flags, cr, data_root),
                     repo, cd / "build.log", env)
        t1 = time.time()
        conv = convert(chunks, k, region, cr, rels[0], cd / "build", work / "texcache")
        conv["attribution"] = attribution(repo, py, rels[0], cd / "region.json", data_root, cd / "build", cd, env)
        tv = round(time.time() - t1, 1)
        with open(work / f"{c['name']}.owned.pkl", "wb") as f:
            pickle.dump(conv, f, protocol=5)
        sizes = {"compile_bytes": _du(cd / "compile"), "build_bytes": _du(cd / "build")}
        if not keep:
            shutil.rmtree(cd / "compile")
            shutil.rmtree(cd / "build")
        timing[c["name"]] = {"compile_s": tc, "build_s": tb, "convert_s": tv, **sizes,
                             "box_km2": round((c["box_mm"][2] - c["box_mm"][0]) * (c["box_mm"][3] - c["box_mm"][1]) / 1e12, 4),
                             "kept_tris": conv["kept_tris"], "dropped_tris": conv["dropped_tris"],
                             "owned_buildings_clipped": conv["owned_buildings_clipped"]}
        log(f"{c['name']}: {timing[c['name']]}")
    shutil.rmtree(repo)
    shutil.rmtree(tmp, ignore_errors=True)
    meta = {"region": str(region_path), "grid": [nx, ny], "halo_m": halo_m, "chunks": chunks, "timing": timing,
            "flags": flags, "products": products}
    (work / "run.json").write_text(json.dumps(meta, indent=1, default=str) + "\n")
    return meta


def attribution(repo, py, rel_dir, region_path, data_root, build_dir, cd, env) -> dict:
    """attribution.build(distributable=True) run in the scratch copy (its pinned registry snapshot lives there)"""
    code = ("import sys, json; sys.path.insert(0, '.'); from pathlib import Path; from compiler import attribution as A\n"
            "rel, reg, dr, bd, out = map(Path, sys.argv[1:6]); rp = bd / 'build_report.json'; raw = rp.read_bytes();"
            " rep = json.loads(raw)\n"
            "doc = A.build(rel, reg, dr, texture_sets=A.texture_sets_from_report(rp, rep),"
            " facts=A.facts_from_report(rp, (raw, rep)), distributable=True)\n"
            "out.write_text(json.dumps(doc, sort_keys=True, default=str))\n")
    run_cmd(["nice", "-n", "19", py, "-I", "-B", "-c", code, str(rel_dir), str(region_path), str(data_root),
             str(build_dir), str(cd / "attribution.json")], repo, cd / "attribution.log", env)
    return json.loads((cd / "attribution.json").read_text())


def _du(p: Path) -> int:
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


def load_run(work: Path) -> tuple:
    meta = json.loads((Path(work) / "run.json").read_text())
    out = []
    for c in meta["chunks"]:
        with open(Path(work) / f"{c['name']}.owned.pkl", "rb") as f:
            out.append(pickle.load(f))
    return meta, out


def stitch(work, region_path, out_dir, denylist_path, three_dir, area="fellspoint_chunked", zone_edge="blend",
           log=print) -> dict:
    """one site from the owned geometry of every chunk (build.assemble: same tiles, zone rule and scans as build_site)"""
    from .zone import Zone
    work = Path(work)
    meta, parts = load_run(work)
    region = json.loads(Path(region_path).read_text())
    _, fr = region_frame(region)
    zone, deny = Zone.load(denylist_path, region, fr.digest)
    amats, relmats, feats, l2 = {}, {}, [], {}
    for p in parts:
        if p["open_only"]:
            raise ChunkError("a chunk build is not open-only")
        for n, m in p["amats"].items():
            if n in amats and amats[n] != m:
                raise ChunkError("one material name, two definitions across chunks")
            amats[n] = m
        for n, m in p["materials"].items():
            if n in relmats and relmats[n] != m:
                raise ChunkError("one release material, two definitions across chunks")
            relmats[n] = m
        feats += p["features"]
        for key, prims in p["l2"].items():
            l2.setdefault(key, []).extend(prims)
    docs = {json.dumps(p["attribution"]["mandatory_attribution"]) for p in parts}
    if len(docs) != 1:
        raise ChunkError("chunks disagree on the required attribution")
    doc = parts[0]["attribution"]
    dl = {json.dumps(p["daylight"], sort_keys=True) for p in parts}
    daylight = parts[0]["daylight"] if len(dl) == 1 else None

    def source():
        for key in sorted(l2):
            by = {}
            for mat, pos, nrm, uv, idx in l2[key]:
                by.setdefault(mat, []).append((pos, nrm, uv, idx))
            yield key, sorted(by.items())

    rel = {"features": feats, "materials": relmats}
    views = lambda lo, hi: WB.start_views(work / "no-build", lo, hi, zone)     # noqa: E731  overviews only
    return WB.assemble(rel, source(), amats, work / "texcache", zone, deny, doc, daylight, views, Path(out_dir), three_dir,
                       area, "Fells Point, Baltimore (chunked build test)", zone_edge, log)


def chunk_flags(flags: list, creg: dict, data_root) -> list:
    """--us-markings must name the OSM file the chunk release was compiled from (the adapter checks its sha256)"""
    out = list(flags)
    if "--us-markings" in out:
        out[out.index("--us-markings") + 1] = str(Path(data_root) / creg["inputs"]["osm"]["path"])
    return out


def chunk_safe_flags(data_root: Path) -> list:
    """the adapter flag set used for the chunk proof: every look option that needs no id-bound derived input and no
    route corridor (facade observations, building shapes, roof elements, height facts, pavilion order, tree evidence and
    OSM furniture are left out: see the design notes)"""
    d = Path(data_root)
    return ["--materials", str(d / "raw/materials"), "--facades", "midatlantic_rowhouse", "--facade-scale",
            "--road-look", "granite_curb", "--daylight", "--material-library", str(d / "raw/materials_new_2026-12-09"),
            "--brick-tint-bounds", "--facade-order", "--us-markings",
            str(d / "raw/osm_fellspoint_north_2026-12-08/overpass.json"), "--level", "o3e_web2_chunk", "--no-zip"]


# ---- comparison of a chunked run against the single-region run of the same box -----------------------------------------
def _tri_rows(parts, mat_codes):
    rows = []
    for p in parts:
        for key, prims in p["l2"].items():
            for mat, pos, nrm, uv, idx in prims:
                t = np.round(pos[idx.reshape(-1, 3)] * 100).astype(np.int64)          # 1 cm
                o = np.lexsort((t[:, :, 2], t[:, :, 1], t[:, :, 0]), axis=1)
                t = np.take_along_axis(t, o[:, :, None], axis=1).reshape(-1, 9)
                code = mat_codes.setdefault(mat, len(mat_codes))
                rows.append(np.column_stack([np.full(len(t), code), t]))
    return np.concatenate(rows) if rows else np.zeros((0, 10), np.int64)


def _tri_area(rows):
    t = rows[:, 1:].reshape(-1, 3, 3) / 100.0
    return np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2


def _cross_chunk(parts, codes) -> int:
    """distinct L2 triangles (1 cm) present in the owned output of more than one chunk (must be 0)"""
    rows = [_tri_rows([p], codes) for p in parts]
    if len(rows) < 2:
        return 0
    allr = np.concatenate(rows)
    src = np.concatenate([np.full(len(r), i) for i, r in enumerate(rows)])
    u, ix = np.unique(allr, axis=0, return_inverse=True)
    ix = ix.ravel()
    n = sum((np.bincount(ix[src == i], minlength=len(u)) > 0).astype(int) for i in range(len(rows)))
    return int((n > 1).sum())


def compare(single_work, chunk_work) -> dict:
    import shapely
    ma, pa = load_run(single_work)
    mb, pb = load_run(chunk_work)
    out = {"features": {}}
    for kind in ("building", "tree"):
        A = {}
        for p in pa:
            for kk, v in p["recs"][kind].items():
                A.setdefault(kk, []).extend(v)
        B, owners = {}, {}
        for p in pb:
            for kk, v in p["recs"][kind].items():
                B.setdefault(kk, []).extend(v)
                owners.setdefault(kk, set()).add(p["chunk"])
        out["features"][kind] = {
            "single": sum(len(v) for v in A.values()), "chunked": sum(len(v) for v in B.values()),
            "missing": len(set(A) - set(B)), "extra": len(set(B) - set(A)),
            "duplicate_keys": sum(1 for kk in B if len(owners[kk]) > 1 or len(B[kk]) > len(A.get(kk, []))),
            "geometry_differs": sum(1 for kk in set(A) & set(B) if sorted(A[kk]) != sorted(B[kk]))}
    for kind in ("area", "line"):
        A, B = {}, {}
        for p in pa:
            for kk, v in p["recs"][kind].items():
                A[kk] = A.get(kk, 0.0) + v
        for p in pb:
            for kk, v in p["recs"][kind].items():
                B[kk] = B.get(kk, 0.0) + v
        diff = {kk: B.get(kk, 0.0) - A.get(kk, 0.0) for kk in set(A) | set(B)}
        cls = {}
        for kk, d in diff.items():
            c = kk.split("|", 1)[0]
            e = cls.setdefault(c, {"keys_single": 0, "keys_chunked": 0, "total_single": 0.0, "total_chunked": 0.0,
                                   "max_abs_key_diff": 0.0})
            e["keys_single"] += kk in A
            e["keys_chunked"] += kk in B
            e["total_single"] += A.get(kk, 0.0)
            e["total_chunked"] += B.get(kk, 0.0)
            e["max_abs_key_diff"] = max(e["max_abs_key_diff"], abs(d))
        out["features"][kind] = {c: {k2: (round(v, 3) if isinstance(v, float) else v) for k2, v in e.items()}
                                 for c, e in sorted(cls.items())}
    # L2 triangles (1 cm grid, material + sorted vertices)
    codes = {}
    ra, rb = _tri_rows(pa, codes), _tri_rows(pb, codes)
    allr = np.concatenate([ra, rb])
    u, inv = np.unique(allr, axis=0, return_inverse=True)
    inv = inv.ravel()
    ca = np.bincount(inv[:len(ra)], minlength=len(u))
    cb = np.bincount(inv[len(ra):], minlength=len(u))
    only_a, only_b = np.maximum(ca - cb, 0), np.maximum(cb - ca, 0)
    area_u = _tri_area(u)
    seams_x = sorted({c["core"][0] for c in mb["chunks"]} - {-math.inf})
    seams_y = sorted({c["core"][1] for c in mb["chunks"]} - {-math.inf})
    cen = u[:, 1:].reshape(-1, 3, 3).mean(axis=1)[:, :2] / 100.0
    dseam = np.full(len(u), np.inf)
    for x in seams_x:
        dseam = np.minimum(dseam, np.abs(cen[:, 0] - x))
    for y in seams_y:
        dseam = np.minimum(dseam, np.abs(cen[:, 1] - y))
    near = dseam <= 10.0
    out["l2_triangles"] = {
        "single": int(len(ra)), "chunked": int(len(rb)), "matched": int(np.minimum(ca, cb).sum()),
        "only_single": int(only_a.sum()), "only_chunked": int(only_b.sum()),
        "only_single_area_m2": round(float((only_a * area_u).sum()), 2),
        "only_chunked_area_m2": round(float((only_b * area_u).sum()), 2),
        "only_single_within_10m_of_a_seam": int(only_a[near].sum()),
        "only_chunked_within_10m_of_a_seam": int(only_b[near].sum()),
        "repeated_within_single": int(np.maximum(ca - 1, 0).sum()),
        "repeated_within_chunked": int(np.maximum(cb - 1, 0).sum()),
        "kept_by_more_than_one_chunk": _cross_chunk(pb, codes)}
    # ground coverage in a +-6 m band around the seams (gaps and overlaps of the visible ground)
    inv_codes = {v: k for k, v in codes.items()}
    ground = np.array([inv_codes[c].startswith(WB.EDGE_GROUND_PREFIX) for c in u[:, 0]])
    t = u[:, 1:].reshape(-1, 3, 3) / 100.0
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flat = np.abs(n[:, 2]) > 0.7 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    band = (dseam <= 6.0) & ground & flat & (area_u > 1e-6)
    res = {}
    for name, cnt in (("single", ca), ("chunked", cb)):
        sel = band & (cnt > 0)
        polys = shapely.polygons(np.concatenate([t[sel][:, :, :2], t[sel][:, :1, :2]], axis=1))
        res[name] = (shapely.union_all(polys), float((_tri_area(u[sel]) * cnt[sel]).sum()))
    ua, sa = res["single"]
    ub, sb = res["chunked"]
    out["seam_ground_band_6m"] = {
        "union_single_m2": round(ua.area, 3), "union_chunked_m2": round(ub.area, 3),
        "gap_m2 (single minus chunked)": round(ua.difference(ub).area, 4),
        "extra_m2 (chunked minus single)": round(ub.difference(ua).area, 4),
        "overlap_single_m2": round(sa - ua.area, 3), "overlap_chunked_m2": round(sb - ub.area, 3)}
    out["timing"] = {"single": ma["timing"], "chunked": mb["timing"]}
    return out
