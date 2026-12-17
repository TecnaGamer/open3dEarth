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
from .diskbudget import DiskBudget, DiskFloor, MIN_JOB, RATE_PER_WORKER, disk_error, guard_band, run_lock
from .zone import FOOTPRINT_PAD_M

GRID_M = 128.0
REPO = Path(__file__).resolve().parents[2]
RASTER_INPUTS = ("dtm", "lidar_surface")
HEAVY = ["flock", "-w", "3000", "/tmp/o3e-heavy.lock", "nice", "-n", "19", "timeout", "5400", "prlimit",
         "--as=8000000000", "env", "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2"]
NON_BUILDING = WB.EDGE_GROUND_PREFIX + ("o3e_v_tree", "o3e_v_bark", "o3e_v_ofu_")


class ChunkError(ValueError):
    pass


class DiskStop(ChunkError):
    def __init__(self):
        super().__init__("stopped at the disk floor (rerun the same command to resume)")


# ---- frames ------------------------------------------------------------------------------------------------------------
def region_frame(region: dict):
    from ..real import pipeline_real as PR
    conv = PR.make_converter(region)
    return conv, PR.region_frame(region, conv)


def frame_map(fc, fr):
    """chunk local metres -> region local metres: p_r = p_c @ M.T + t (exact rigid map through ECEF)"""
    from ..coordinates import Q
    if tuple(fc.origin_q) == tuple(fr.origin_q) and tuple(fc.basis_hex) == tuple(fr.basis_hex):
        # Preserve positions on cell edges and quantization ties on the 1x1 path.
        return np.eye(3), np.zeros(3)
    Bc, Br = np.asarray(fc.basis, np.float64), np.asarray(fr.basis, np.float64)
    d = np.array([a - b for a, b in zip(fc.origin_q, fr.origin_q)], np.float64) * Q
    return Br @ Bc.T, Br @ d


def site_local(fr, k) -> np.ndarray:
    """CITY-1: LocalFrame.ecef_q_to_local without the 8,192 m extent guard (same arithmetic, so the same floats inside the
    extent). The site frame of a whole city (about 16.5 x 21 km) is a float64 ENU frame for tile placement only; the
    compiler's quantised 8,192 m contract still holds inside every chunk, which is compiled in its own frame."""
    from ..coordinates import Q
    k = np.asarray(k, np.int64).reshape(-1, 3)
    d = (k - np.asarray(fr.origin_q, dtype=np.int64)).astype(np.float64) * Q
    b = fr.basis
    out = np.empty(d.shape, dtype=np.float64)
    for r in range(3):
        out[:, r] = (d[:, 0] * b[r, 0] + d[:, 1] * b[r, 1]) + d[:, 2] * b[r, 2]
    return out


def utm_affine(region: dict, tol: float = 0.05):
    """-> (A, b) with local = A @ utm + b (UTM metres -> region local x, y; near-affine over a city, error checked).
    tol (CITY-1): the city plan only uses the map for chunk boxes that carry a 128 m halo."""
    conv, fr = region_frame(region)
    bb = np.asarray(region["bbox_mm"], np.float64) / 1000.0
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    P = np.array([[cx, cy, 0], [cx + 1000, cy, 0], [cx, cy + 1000, 0]], np.float64)
    L = site_local(fr, conv.to_ecef_q(P))[:, :2]
    A = np.column_stack([(L[1] - L[0]) / 1000, (L[2] - L[0]) / 1000])
    b = L[0] - A @ P[0, :2]
    corners = np.array([[bb[0], bb[1], 0], [bb[2], bb[3], 0], [bb[0], bb[3], 0], [bb[2], bb[1], 0]])
    err = np.abs(site_local(fr, conv.to_ecef_q(corners))[:, :2] - (corners[:, :2] @ A.T + b)).max()
    if err > tol:
        raise ChunkError(f"UTM -> local is not affine within {tol} m over the region ({err:.3f} m)")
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
            name = f"c{i}{j}" if nx <= 10 and ny <= 10 else f"c{i}_{j}"     # CITY-1: c1_11 vs c11_1 never collide
            chunks.append({"name": name, "i": i, "j": j, "core": core, "box_mm": box})
    check_unique(chunks)
    return chunks


def check_unique(chunks) -> None:
    """CITY-1: chunk names are job ids, file names and store names: a duplicate is refused before any job exists"""
    names = [c["name"] for c in chunks]
    if len(set(names)) != len(names) or any(not n or "/" in n or n.startswith(".") for n in names):
        raise ChunkError("duplicate or invalid chunk names in the plan")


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


def owner_of(chunks, xy, *, outside_city=()) -> np.ndarray:
    """Active index, or -1 only inside a pinned outside core. Void / unknown owners are errors."""
    xy = np.asarray(xy, np.float64).reshape(-1, 2)
    out = np.full(len(xy), -1)
    for k, c in enumerate(chunks):
        out[in_core(c["core"], xy)] = k
    missing = out < 0
    if missing.any():
        for c in outside_city:
            missing &= ~in_core(c["core"], xy)
        if missing.any():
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
    try:
        with rasterio.open(tmp, "w", **prof) as out:
            out.write(data, 1)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
    return sha256_file(dst)


def chunk_region(region: dict, chunk: dict, data_root: Path, rel_dir: str, osm_doc=None) -> tuple:
    """-> (chunk region dict, [(source_id, sha256, parent sha256)]) ; crops go to <data_root>/<rel_dir>/<chunk>/.
    osm_doc (CITY-1): the region OSM document already cut to the chunk box + margin (osm_precrop) instead of the whole file"""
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
    # Both path-based readers see the same whole elements, before building removal.
    cut = None if osm_doc is None else data_root / rel_dir / chunk["name"] / ".osm_src.json"
    try:
        if cut is not None:
            cut.parent.mkdir(parents=True, exist_ok=True)
            cut.write_text(json.dumps(osm_doc))
        if "shore_obs" in r["inputs"]:
            products.append(chunk_shore_obs(r, chunk, data_root, rel_dir, cut))
        chunk_osm(region, r, chunk, data_root, rel_dir, cut)
    finally:
        if cut is not None:
            cut.unlink(missing_ok=True)
    return r, products


def chunk_osm(region: dict, r: dict, chunk: dict, data_root: Path, rel_dir: str, cut=None) -> int:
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
    if not edges and cut is None:
        return 0
    if not edges:                                         # CITY-1: still write the chunk's cut document
        edges = [shapely.LineString([(b[0] - 1e6, b[1] - 1e6), (b[0] - 1e6 + 1, b[1] - 1e6)])]
    edge = shapely.MultiLineString(edges)
    src = data_root / region["inputs"]["osm"]["path"]
    if cut is None:
        inp = sources.open_input("osm", region["inputs"]["osm"], str(data_root))
        osm, _ = load_osm(inp, bb, region["crs_epsg"])
        doc = json.loads(src.read_bytes())
    else:                                                 # CITY-1: the chunk's pre-cut document (osm_precrop)
        import types
        osm, _ = load_osm(types.SimpleNamespace(path=cut), bb, region["crs_epsg"])
        doc = json.loads(cut.read_bytes())
    drop = {rec.key for rec in osm["building"] if rec.geom.intersects(edge)}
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


def chunk_shore_obs(r: dict, chunk: dict, data_root: Path, rel_dir: str, cut=None) -> tuple:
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
    osm = cut if cut is not None else data_root / r["inputs"]["osm"]["path"]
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


def dirty_overlay(prefixes=("compiler/adapters/", "compiler/web/", "compiler/instr/")) -> list:
    """WEB-3: tracked files under `prefixes` that differ from HEAD in the working tree (an opt-in flag under test lives there)"""
    out = subprocess.run(["git", "-C", str(REPO), "diff", "--name-only", "HEAD", "--"] + list(prefixes), check=True,
                         capture_output=True, text=True).stdout.split()
    return sorted(p for p in out if (REPO / p).is_file())


def scratch_repo(work: Path, products: list, overlay=()) -> Path:
    """clean `git archive HEAD` copy; its terms registry gets LOCAL-PROOF product records for the chunk crops. `overlay`
    (WEB-3): repository-relative tracked files copied from the working tree over the archive (recorded with sha256)."""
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
            reviewed = crop_terms_status()["status"] == "REVIEWED"           # CITY-1: compiler/terms/derived_products.json
            recs[0]["products"].append({
                "source_id": src, "sha256": sha, "label": "DEDUCED",
                "product": (f"window crop of listed product {parent} (rule window_crop@1, compiler/terms/derived_products.json)"
                            if reviewed else
                            f"LOCAL-PROOF (WEB-2 chunk engine, not reviewed): window crop of product {parent}"),
                "basis": "DEDUCED: a window crop with unchanged values carries the terms of the listed parent product."})
        elif not any(p["sha256"] == parent for p in recs[0]["products"]):
            raise ChunkError("the parent raster of a crop is not a listed product")
    reg_p.write_text(json.dumps(reg, indent=1) + "\n")
    lines = [f"git archive of {head.strip()} + LOCAL-PROOF registry products"]
    for rel in overlay:
        src, dst = REPO / rel, repo / rel
        if not src.resolve().is_relative_to(REPO) or not src.is_file() or rel.startswith("compiler/terms/"):
            raise ChunkError("overlay file outside the repository or in the terms registry")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        lines.append(f"overlay {rel} sha256:{sha256_file(src)}")
    (repo / "WEB2_SCRATCH.txt").write_text("\n".join(lines) + "\n")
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


def convert(chunks, k, region, creg, rel_dir: Path, build_dir: Path, texdir: Path, facades=None, extra_mats=(),
            photo_sections=WB.PHOTO_SECTIONS, photo_fact_sources=WB.PHOTO_FACT_SOURCES, *, outside_city=()) -> dict:
    """-> owned geometry of chunk k in the region frame (see module docstring).
    facades (CITY-1, compiler/web/facades.Plan of this chunk level): every facade-material triangle of the WHOLE chunk level
    (owned or not) is counted against the emitter's output (Plan.drop / check_dropped) before ownership; the owned ones stay
    in the output (they still feed the site's mean look), the stitch draws them from the facade objects. extra_mats: materials
    whose definitions and textures the output must carry although no owned tile triangle uses them (the owned buildings'
    facade materials). photo_sections / photo_fact_sources (CITY-1): the open-only gate accepts what build_site accepts."""
    import shapely
    import shapely.affinity
    from .. import product_formats as pf
    core = chunks[k]["core"]
    _, fr = region_frame(region)
    _, fc = region_frame(creg)
    M, t = frame_map(fc, fr)
    A, b = utm_affine(region, tol=0.5)           # CITY-1: only for the clipped-building count (0.31 m over the city frame)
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
            o = int(owner_of(chunks, [[rp.x, rp.y]], outside_city=outside_city)[0])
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
                if facades is not None and mat in facades.mats:          # CITY-1: whole level, before ownership
                    facades.drop(mat, pos + off, idx.reshape(-1, 3))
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
    fac_drop = facades.check_dropped() if facades is not None else None
    used_mats |= set(extra_mats or ())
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
                    tmpd = dst.with_name(f".{dst.name}.{os.getpid()}.{id(m)}.tmp")
                    try:
                        shutil.copyfile(src, tmpd)
                        os.replace(tmpd, dst)
                    finally:
                        tmpd.unlink(missing_ok=True)
                st[key] = f"/{dst.name}"
        mats[name] = m
    # feature records for the count comparison (stable identity = class + external key; geometry in ECEF quanta)
    recs = {"building": {}, "area": {}, "tree": {}, "line": {}}
    for f in pf.read_features(rel_dir):
        ext = "|".join(f"{s}:{x}" for s, x in f["external_keys"])
        q = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        loc = site_local(fr, q) if len(q) else np.zeros((0, 3))
        tri = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        geo = hashlib.sha256(q.tobytes() + tri.tobytes()).hexdigest()[:16]
        if f["class"] == "building":
            fp = WB.footprint(loc, tri) if len(tri) else None
            if fp is None:
                continue
            rp = fp.representative_point()
            if owner_of(chunks, [[rp.x, rp.y]], outside_city=outside_city)[0] == k:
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
    # WEB-3: frame-free facade signatures of the owned buildings (decisions + relative numbers), by stable identity
    lay_p = build_dir / "facade_layouts.json"
    if lay_p.is_file():
        ext_of = {f["feature_id"]: "|".join(f"{s}:{x}" for s, x in f["external_keys"]) for f in pf.read_features(rel_dir)
                  if f["class"] == "building"}
        lays = WB._json(lay_p)["layouts"]
        lays = lays.values() if isinstance(lays, dict) else lays
        recs["facade"] = {}
        for lay in lays:
            ext = ext_of.get(lay.get("feature_id"))
            if ext is not None and ext in recs["building"]:
                recs["facade"].setdefault(ext, []).append(facade_signature(lay))
                recs.setdefault("facade_layouts", {}).setdefault(ext, []).append(lay)
    report = WB._json(build_dir / "build_report.json")
    out = {"chunk": chunks[k]["name"], "features": feats, "materials": rel["materials"], "l2": l2, "amats": mats,
           "recs": recs, "daylight": report.get("daylight"), "kept_tris": kept, "dropped_tris": dropped,
           "owned_buildings_clipped": clipped, "open_only": chunk_gate(report, build_dir, photo_sections, photo_fact_sources)}
    if fac_drop is not None:
        out["extra"] = {"facade_drop": fac_drop}
    return out


def chunk_gate(report: dict, build_dir: Path, photo_sections=WB.PHOTO_SECTIONS, photo_fact_sources=WB.PHOTO_FACT_SOURCES):
    """CITY-1 (task item 5): the open-only gate of a chunk level = the gate of build_site (WEB-5): report sections from
    non-OPEN inputs accepted by name (photo_sections), facade facts of accepted fact-source keys (photo_fact_sources) that
    the report declares, the facade layouts walked too. -> problems ([] = accepted). Strict WEB-3 gate: both ()."""
    lp = Path(build_dir) / "facade_layouts.json"
    layouts = WB._json(lp) if lp.is_file() else None
    obs_src = (((report.get("facades") or {}).get("observations") or {}).get("sources") or {})
    keys = tuple(x for x in (photo_fact_sources or ()) if x in obs_src)
    return WB.scan.open_only_problems(report, layouts, accept=tuple(photo_sections or ()), accept_fact_sources=keys)


def facade_signature(layout: dict) -> tuple:
    """WEB-3: a facade layout record as (digest of its DECISIONS, numbers relative to the building): every string, int and
    bool in canonical order (wall material, storey count, element types and materials ...) hashed; every float made
    frame-free (an element's u minus its wall's u start, v minus the building's z0; the wall plane and z0 themselves left
    out) and listed in the same order. Two builds drew the same facade when digests are equal and numbers agree."""
    z0 = float((layout.get("floors") or {}).get("z0") or 0.0)
    disc, nums = [], []

    def walk(o, key, u0):
        if isinstance(o, dict):
            for k in sorted(o):
                if k in ("feature_id", "plane", "source") or (k == "z0" and key == "floors"):
                    continue
                if k == "u" and key == "wall":
                    continue
                walk(o[k], k, u0)
        elif isinstance(o, list):
            if key in ("u", "v") and len(o) == 2 and all(isinstance(x, (int, float)) for x in o):
                ref = u0 if key == "u" else z0
                disc.append(key)
                nums.extend(float(x) - ref for x in o)
                return
            disc.append(f"[{len(o)}")
            for x in o:
                walk(x, key, u0)
        elif isinstance(o, bool) or isinstance(o, str) or o is None:
            disc.append(f"{key}={o!r}")
        elif isinstance(o, (int, float)):              # ints too: a rounded absolute value may be written as an int
            disc.append(key)
            nums.append(float(o))

    for w in layout.get("walls") or []:
        disc.append("wall")
        walk(w, "wall", float((w.get("u") or [0.0])[0]))
    walk({k: v for k, v in layout.items() if k != "walls"}, "", 0.0)
    return hashlib.sha256("\n".join(disc).encode()).hexdigest()[:16], [round(x, 4) for x in nums]


# ---- the whole run -------------------------------------------------------------------------------------------------------
def kill_session(sid: int, sig) -> int:
    """signal every process of session `sid` (a step started with start_new_session: ours only; `timeout` moves its child
    into another process group, so a process-group kill would miss it). -> number signalled"""
    n = 0
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            st = (d / "stat").read_text()
        except OSError:
            continue
        if int(st[st.rindex(")") + 2:].split()[3]) == sid:
            try:
                os.kill(int(d.name), sig)
                n += 1
            except OSError:
                pass
    return n


def kill_orphans(pidfile: Path, wait_s: float = 30.0) -> int:
    """CITY-1: a step this scheduler started (boot, session leader pid and start recorded by run_cmd) that
    outlived its scheduler (SIGKILL, crash) is stopped before its chunk is built again: SIGTERM to its own session, then
    SIGKILL after wait_s. A reused pid (other start time) is never signalled. -> processes signalled"""
    import signal
    pidfile = Path(pidfile)
    if not pidfile.is_file():
        return 0
    try:
        rec = json.loads(pidfile.read_text())
    except (OSError, ValueError):
        pidfile.unlink(missing_ok=True)
        return 0
    pid, start = int(rec.get("pid", -1)), rec.get("start")
    n = 0
    if pid > 0 and _same_process(rec):
        n = kill_session(pid, signal.SIGTERM)
        t0 = time.time()
        while _proc_start(pid) == start and time.time() - t0 < wait_s:
            time.sleep(0.5)
        if _proc_start(pid) == start:
            n += kill_session(pid, signal.SIGKILL)
    pidfile.unlink(missing_ok=True)
    return n


def run_cmd(cmd, cwd, log_path, env_extra=None, stats=None, stop=None, pidfile=None):
    """-> wall seconds; `stats` (WEB-3) gets the peak RSS in MB of the step's process tree (wait4: the largest reaped
    process of the tree, Linux). `stop` (WEB-3, threading.Event): when set, the step's own process group is terminated
    and JobStopped raised (hard HOLD); the step runs in its own session so only its own processes are signalled."""
    import signal
    env = dict(os.environ, **(env_extra or {}))
    t0 = time.time()
    with open(log_path, "w") as lf:
        p = subprocess.Popen(cmd, cwd=cwd, stdout=lf, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        if pidfile is not None:
            try:
                atomic_write(Path(pidfile), json.dumps(_process_identity(p.pid)).encode())
            except BaseException:  # a full volume must not leave an untracked writer
                kill_session(p.pid, signal.SIGKILL)
                p.wait()
                raise
        while True:
            pid, status, ru = os.wait4(p.pid, 0 if stop is None else os.WNOHANG)
            if pid == p.pid:
                break
            if stop is not None and stop.is_set():
                kill_session(p.pid, signal.SIGTERM)
                try:
                    os.wait4(p.pid, 0)
                except ChildProcessError:
                    pass
                kill_session(p.pid, signal.SIGKILL)         # CITY-1: grandchildren that ignored SIGTERM
                if pidfile is not None:
                    Path(pidfile).unlink(missing_ok=True)
                raise JobStopped()
            time.sleep(1.0)
        p.returncode = os.waitstatus_to_exitcode(status)
    if pidfile is not None:
        Path(pidfile).unlink(missing_ok=True)
    if stats is not None:
        stats["peak_rss_mb"] = round(ru.ru_maxrss / 1024.0, 1)
    if p.returncode != 0:
        raise ChunkError(f"step failed ({p.returncode}): see {log_path}")
    return round(time.time() - t0, 1)


# ---- WEB-3 resumable job table + scheduler (research/places/web3/DESIGN_NOTES.md C1) ------------------------------------------
JOB_STATES = ("pending", "building", "done", "failed")
JOB_SCHEMA = "o3e.web.jobs@1"


def _proc_start(pid: int):
    """process start time (clock ticks since boot, /proc/<pid>/stat field 22) or None when the process does not exist"""
    try:
        st = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return None
    fields = st[st.rindex(")") + 2:].split()
    return None if fields[0] == "Z" else int(fields[19])


def _boot_id():
    from uuid import UUID
    return str(UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip()))


def _process_identity(pid):
    return {"pid": pid, "start": _proc_start(pid), "boot_id": _boot_id()}


def _same_process(record):
    if _proc_start(int(record.get("pid", -1))) != record.get("start") or record.get("start") is None:
        return False
    if not record.get("boot_id"):
        raise ChunkError("cannot verify a live legacy process without boot identity")
    return record["boot_id"] == _boot_id()


def _host_id():
    import socket
    return hashlib.sha256(socket.gethostname().encode()).hexdigest()


def job_owner(token: str) -> dict:
    return dict(_process_identity(os.getpid()), host=_host_id(), token=token)


def owner_alive(owner: dict) -> bool:
    """True when the owner process still runs (same host, boot, pid and start time). An
    owner on another host cannot be checked here and counts as alive."""
    import socket
    if not owner:
        return False
    if owner.get("host") not in (_host_id(), socket.gethostname()):  # also recognize legacy local rows
        return True
    return _same_process(owner)


def atomic_write(path: Path, data: bytes, *, budget=None) -> None:
    """tmp file in the same directory, fsync, rename over the target, fsync the directory: a reader sees old or new bytes"""
    path = Path(path)
    if budget:
        budget.check(len(data), path=path.parent)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:                           # CITY-1: disk full or a signal: no partial tmp file left behind
        tmp.unlink(missing_ok=True)
        raise
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class JobTable:
    """one JSON table per run: {schema, plan: digest of the chunk plan, jobs: {name: {state, attempts, owner, output,
    sha256, error, result, t, disk (only during a budgeted claim)}}}. Every change runs under an exclusive flock and is written atomically. States: pending ->
    building -> done | failed (a failed job returns to pending while attempts < max_attempts)."""

    def __init__(self, path, max_attempts: int = 3, log=print, *, budget=None, requests=None):
        self.budget, self.requests = budget, requests
        self.path, self.max_attempts, self.log = Path(path), max_attempts, log
        self.lock_path = self.path.with_name(self.path.name + ".lock")

    def _locked(self):
        import contextlib
        import fcntl

        @contextlib.contextmanager
        def cm():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.lock_path, "a+") as lf:
                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
        return cm()

    def read(self) -> dict:
        return json.loads(self.path.read_text())

    def _write(self, doc: dict, *, releasing=False) -> None:
        data = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
        # The old table still exists while its replacement is written. Only a
        # best-effort release after cancellation can draw on the emergency margin.
        if self.budget and not releasing:
            self.budget.check(len(data), doc["jobs"])
        atomic_write(self.path, data)

    def init(self, names, plan_digest: str) -> dict:
        """create the table (all pending) or open the existing one; a table of another plan is refused"""
        with self._locked():
            if self.path.exists():
                doc = self.read()
                if doc.get("schema") != JOB_SCHEMA or doc.get("plan") != plan_digest or sorted(doc["jobs"]) != sorted(names):
                    raise ChunkError("the job table belongs to another chunk plan")
                return doc
            doc = {"schema": JOB_SCHEMA, "plan": plan_digest,
                   "jobs": {n: {"state": "pending", "attempts": 0, "order": i} for i, n in enumerate(names)}}
            self._write(doc)
            return doc

    def check_disk(self, n=0, token=None):
        if self.budget:
            with self._locked():
                doc = self.read()
                extension = self.budget.check(n, doc["jobs"], token)
                if extension:
                    name, size = extension
                    self._own(doc, name, token)["disk"]["bytes"] = size
                    self._write(doc)  # charge the replacement table too, before the owner can write
                    self.log(f"{name}: reservation grew to {size} B, sampled peak {self.budget.peaks[name]} B")

    def fits_after_release(self, name):
        """Cancellation decision only. The reservation stays live until the worker exits."""
        with self._locked():
            jobs = self.read()["jobs"]
            del jobs[name]
            try:
                self.budget.check(rows=jobs)
            except DiskFloor:
                return False
            return True

    @staticmethod
    def _recover_dead(doc, alive):
        out = []
        for n, j in sorted(doc["jobs"].items()):
            if j["state"] == "building" and not alive(j.get("owner")):
                j.pop("disk", None)
                j.update(state="pending", owner=None, error="owner gone (crash or kill); restarted")
                out.append((n, "stale building"))
        return out

    def recover(self, alive=owner_alive) -> list:
        """restart safety: a building job whose owner is gone returns to pending; a done job whose output is missing or
        changed returns to pending. -> [(name, reason)]"""
        with self._locked():
            doc = self.read()
            out = self._recover_dead(doc, alive)
            for n, j in sorted(doc["jobs"].items()):
                if j["state"] == "done":
                    o = Path(j.get("output") or "")
                    if not o.is_file() or sha256_file(o) != j.get("sha256"):
                        j.update(state="pending", owner=None, error="output missing or changed")
                        out.append((n, "done output missing or changed"))
            if out:
                self._write(doc)
        return out

    def claim(self, token: str):
        """-> name of the next pending job (table order), now building and owned by this process; None when none"""
        with self._locked():
            doc = self.read()
            if self.budget:
                self._recover_dead(doc, owner_alive)
                if any(j["state"] == "building" and j["owner"]["token"] == token for j in doc["jobs"].values()):
                    raise ChunkError("duplicate live job token")
            for n, j in sorted(doc["jobs"].items(), key=lambda kv: kv[1]["order"]):
                if j["state"] == "pending":
                    if self.budget:
                        j["disk"] = self.budget.reserve(n, self.requests[n], doc["jobs"])
                    j.update(state="building", owner=job_owner(token), attempts=j["attempts"] + 1, t=time.time())
                    self._write(doc)
                    return n
        return None

    def _own(self, doc, name, token):
        j = doc["jobs"][name]
        if j["state"] != "building" or (j.get("owner") or {}).get("token") != token:
            raise ChunkError("job not building under this owner")
        return j

    def done(self, name: str, token: str, output, result=None) -> None:
        with self._locked():
            doc = self.read()
            j = self._own(doc, name, token)
            j.pop("disk", None)
            j.update(state="done", owner=None, output=str(output), sha256=sha256_file(Path(output)), error=None,
                     result=result, t=time.time())
            self._write(doc)

    def fail(self, name: str, token: str, error: str, count: bool = True) -> str:
        """-> the new state: failed after max_attempts, else pending (count=False: a HOLD release, attempt not counted)"""
        with self._locked():
            doc = self.read()
            j = self._own(doc, name, token)
            if not count:
                j["attempts"] -= 1
            j.pop("disk", None)
            st = "failed" if count and j["attempts"] >= self.max_attempts else "pending"
            j.update(state=st, owner=None, error=str(error)[:300], t=time.time())
            self._write(doc, releasing=not count)
            return st

    def retry_failed(self) -> list:
        with self._locked():
            doc = self.read()
            names = [n for n, j in doc["jobs"].items() if j["state"] == "failed"]
            for n in names:
                doc["jobs"][n].update(state="pending", attempts=0)
            if names:
                self._write(doc)
            return names

    def summary(self) -> dict:
        doc = self.read()
        return {s: sum(1 for j in doc["jobs"].values() if j["state"] == s) for s in JOB_STATES}


def mem_available_mb() -> float:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024.0
    return 0.0


def hold_state(paths) -> str | None:
    """"hard" when a hold file says hard (stop now: own workers are stopped and their jobs released), "soft" when any hold
    file exists (no new job), else None. HOLD messages from other users of the PC (BeamNG tests) are turned into such a
    file by the coordinator; the GPU hold file of the GPU sharing protocol counts too."""
    st = None
    for p in paths or ():
        p = Path(p).expanduser()
        if p.exists():
            try:
                txt = p.read_text().strip().lower() if p.is_file() else ""
            except OSError:
                txt = ""
            st = "hard" if txt.startswith("hard") else (st or "soft")
    return st


class JobStopped(Exception):
    """raised inside a worker when a hard HOLD released its job (not a failure)"""


class _JobEvent:
    """CITY-1: the stop flag one job sees: set by the run-wide stop (hard HOLD, signal) or by its own release (watchdog)"""

    def __init__(self, glob):
        import threading
        self.glob, self.own = glob, threading.Event()

    def is_set(self) -> bool:
        return self.glob.is_set() or self.own.is_set()


def load_allowed(workers: int, running: int, threads_per_job: float = 2.0, load_fn=None, ncpu=None) -> int:
    """CITY-1 load-aware worker count: the cores other users keep busy (1-minute load minus our own running jobs'
    threads) are left to them; never more than `workers`, at least 1."""
    if load_fn is None:
        return workers
    ncpu = ncpu or os.cpu_count() or 1
    others = max(0.0, float(load_fn()) - running * threads_per_job)
    return max(1, min(workers, int((ncpu - others) // threads_per_job)))


def run_jobs(table: JobTable, work_fn, workers: int = 1, hold_paths=(), mem_job_mb: float = 4500.0,
             mem_reserve_mb: float = 6000.0, poll_s: float = 5.0, log=print, stop_event=None, mem_fn=mem_available_mb,
             max_wait_s: float | None = None, mem_floor_mb: float | None = None, load_fn=None,
             threads_per_job: float = 2.0) -> dict:
    """Run pending jobs. A budgeted table admits and reserves under one lock.
    Refusal closes admission. Drain admitted jobs while safe, cancel on a watchdog
    trip or ENOSPC. Always join before the caller removes shared scratch files."""
    import threading
    import uuid
    stop = stop_event or threading.Event()
    wake, disk_stop = threading.Event(), threading.Event()
    running, errors = {}, []
    stats = {"released_low_memory": 0, "waits_disk": 0, "waits_load": 0}
    if table.budget:
        stats["disk_guard_bytes"] = table.budget.guard

    def halt(exc):
        if not disk_error(exc):
            errors.append(exc)
        else:
            disk_stop.set()
        stop.set()
        wake.set()

    def worker(name, token, ev):
        try:
            try:
                out, res = work_fn(name, token, ev)
                if disk_stop.is_set() and ev.is_set():
                    raise JobStopped()
                table.done(name, token, out, res)
            except Exception as exc:
                if disk_error(exc):
                    halt(exc)
                release = isinstance(exc, JobStopped) or disk_error(exc) or ev.is_set()
                if disk_error(exc) and table.budget:
                    log(f"{name}: disk stop ({exc}), sampled peak {table.budget.peaks.get(name, 0)} B")
                state = table.fail(name, token, f"{type(exc).__name__}: {exc}", count=not release)
                log(f"{name}: {state} ({type(exc).__name__})")
            else:
                log(f"{name}: done")
        except BaseException as exc:  # even a failed release must reach the scheduler
            halt(exc)
        finally:
            wake.set()

    def schedule():
        table.recover()
        t_wait = time.monotonic()
        while True:
            wake.clear()
            for name, (th, ev) in list(running.items()):
                if not th.is_alive():
                    th.join()
                    del running[name]
            n_run = len(running)
            h = hold_state(hold_paths)
            if h == "hard":
                stop.set()
            if stop.is_set():
                return
            summ = table.summary()
            if n_run == 0 and (not summ["pending"] or disk_stop.is_set()):
                return
            if n_run and table.budget:
                try:
                    table.check_disk()
                except DiskFloor as exc:
                    newest = next(reversed(running))
                    ev = running[newest][1]
                    already_stopping = ev.own.is_set()
                    disk_stop.set()
                    ev.own.set()
                    stats["disk_released"] = newest
                    log(f"{newest}: released by disk watchdog ({exc})")
                    if already_stopping or not table.fits_after_release(newest):
                        halt(exc)
                        return
                    wake.wait(poll_s)
                    continue
            low = mem_floor_mb is not None and n_run > 0 and mem_fn() < mem_floor_mb
            if low and not any(e.own.is_set() for _, e in running.values()):
                newest = next(reversed(running))
                running[newest][1].own.set()
                stats["released_low_memory"] += 1
                log(f"{newest}: released by memory watchdog")
            allowed = load_allowed(workers, n_run, threads_per_job, load_fn)
            if n_run >= allowed and n_run < workers:
                stats["waits_load"] += 1
            if (not disk_stop.is_set() and h is None and n_run < allowed and summ["pending"] and not low
                    and mem_fn() >= mem_job_mb + mem_reserve_mb):
                token = uuid.uuid4().hex
                try:
                    name = table.claim(token)
                except DiskFloor as exc:
                    log(f"disk admission stopped ({exc})")
                    stats["waits_disk"] += 1
                    disk_stop.set()
                    continue
                if name is not None:
                    ev = _JobEvent(stop)
                    th = threading.Thread(target=worker, args=(name, token, ev), daemon=False)
                    try:
                        th.start()
                    except BaseException:
                        table.fail(name, token, "worker did not start", count=False)
                        raise
                    running[name] = (th, ev)
                    t_wait = time.monotonic()
                    continue
            if max_wait_s is not None and not n_run and time.monotonic() - t_wait > max_wait_s:
                return
            wake.wait(poll_s)

    try:
        schedule()
    except BaseException as exc:
        halt(exc)
    finally:
        for th, _ in running.values():
            th.join()
    if errors:
        raise errors[0]
    out = table.summary()
    if disk_stop.is_set():
        out["status"] = "disk_floor"
    if mem_floor_mb is not None or load_fn is not None or table.budget:
        out["scheduler"] = stats
    return out


# ---- CITY-1 helpers (research/places/city1/DESIGN_NOTES.md) --------------------------------------------------------------
CODE_FILES = ("compiler/web/*.py", "compiler/web/static/*.js", "compiler/instr/*.py", "compiler/instr/js/*.mjs",
              "compiler/instr/js/*.json")


def code_version(overlay=()) -> dict:
    """the code a chunk output depends on: HEAD + the working-tree digests of compiler/web and compiler/instr (the steps
    run from the HEAD archive + overlay, the conversion from the working tree). Part of the plan digest (version_lock)."""
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], check=True, capture_output=True,
                          text=True).stdout.strip()
    files = sorted({p for g in CODE_FILES for p in REPO.glob(g) if p.is_file()})
    return {"head": head, "files": {p.relative_to(REPO).as_posix(): sha256_file(p) for p in files},
            "overlay": {o: sha256_file(REPO / o) for o in overlay}}


def _lonlat_box(region: dict, box_mm, margin_m: float):
    from pyproj import Transformer
    t = Transformer.from_crs(int(region["crs_epsg"]), 4326, always_xy=True)
    x0, y0, x1, y1 = (v / 1000.0 for v in box_mm)
    x0, y0, x1, y1 = x0 - margin_m, y0 - margin_m, x1 + margin_m, y1 + margin_m
    xs = np.array([x0, x1, x1, x0, (x0 + x1) / 2, (x0 + x1) / 2, x0, x1])
    ys = np.array([y0, y0, y1, y1, y0, y1, (y0 + y1) / 2, (y0 + y1) / 2])
    lon, lat = t.transform(xs, ys)
    return float(np.min(lon)), float(np.min(lat)), float(np.max(lon)), float(np.max(lat))


def _elem_bounds(e):
    """lon/lat bounds of an OSM element (overpass 'out geom' JSON) or None when it carries no geometry"""
    if e.get("type") == "node" and "lat" in e:
        return e["lon"], e["lat"], e["lon"], e["lat"]
    b = e.get("bounds")
    if b:
        return b["minlon"], b["minlat"], b["maxlon"], b["maxlat"]
    pts = [p for p in (e.get("geometry") or []) if p] + \
        [p for m in (e.get("members") or []) for p in (m.get("geometry") or []) if p]
    if "lat" in e.get("center", {}):
        pts.append(e["center"])
    if not pts:
        return None
    return (min(p["lon"] for p in pts), min(p["lat"] for p in pts), max(p["lon"] for p in pts), max(p["lat"] for p in pts))


def osm_precrop(region: dict, chunks: list, data_root: Path, out_dir: Path, margin_m: float, *, budget=None) -> dict:
    """CITY-1: the region OSM document parsed ONCE and cut per chunk to the elements whose bounds meet the chunk box grown
    by margin_m (whole elements, original order; elements without geometry kept): {chunk name: zstd file}. The per-chunk
    OSM input is then made from this small document (chunk_osm), never by re-reading the whole city file per chunk."""
    from compression import zstd
    src = Path(data_root) / region["inputs"]["osm"]["path"]
    sha = sha256_file(src)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = out_dir / "source.json"
    want = {"sha256": sha, "margin_m": margin_m, "chunks": {c["name"]: c["box_mm"] for c in chunks}}
    out = {c["name"]: out_dir / f"{c['name']}.json.zst" for c in chunks}
    if stamp.is_file() and json.loads(stamp.read_text()) == want and all(p.is_file() for p in out.values()):
        return out
    stamp.unlink(missing_ok=True)  # a partial recut must not validate against an old stamp
    doc = json.loads(src.read_bytes())
    bnds = [_elem_bounds(e) for e in doc["elements"]]
    head = {k: v for k, v in doc.items() if k != "elements"}
    for c in chunks:
        lo0, la0, lo1, la1 = _lonlat_box(region, c["box_mm"], margin_m)
        keep = [e for e, b in zip(doc["elements"], bnds)
                if b is None or not (b[2] < lo0 or b[0] > lo1 or b[3] < la0 or b[1] > la1)]
        atomic_write(out[c["name"]], zstd.compress(json.dumps(dict(head, elements=keep)).encode(), 10), budget=budget)
    atomic_write(stamp, json.dumps(want, sort_keys=True).encode(), budget=budget)
    return out


def load_osm_doc(path):
    if path is None:
        return None
    from compression import zstd
    return json.loads(zstd.decompress(Path(path).read_bytes()))


def verify_crops(region: dict, chunk: dict, creg: dict, data_root: Path) -> None:
    """CITY-1: every raster crop of a chunk region is a pure window of its parent: same CRS, same pixel size, origin on the
    parent's pixel grid, values bit-identical to the parent's window (re-read). Fail closed (ChunkError)."""
    import rasterio
    from rasterio.windows import from_bounds
    for name in RASTER_INPUTS:
        if creg["inputs"][name]["path"] == region["inputs"][name]["path"]:
            continue
        with rasterio.open(Path(data_root) / region["inputs"][name]["path"]) as par, \
                rasterio.open(Path(data_root) / creg["inputs"][name]["path"]) as cr:
            if par.crs != cr.crs or par.res != cr.res or par.dtypes != cr.dtypes or par.count != cr.count:
                raise ChunkError(f"{name}: crop is not a window of its parent (CRS, resolution or type differ)")
            win = from_bounds(*cr.bounds, par.transform)
            if any(abs(v - round(v)) > 1e-6 for v in (win.col_off, win.row_off, win.width, win.height)):
                raise ChunkError(f"{name}: crop is not on the parent's pixel grid")
            from rasterio.windows import Window
            w = Window(int(round(win.col_off)), int(round(win.row_off)), int(round(win.width)), int(round(win.height)))
            a, b = par.read(1, window=w), cr.read(1)
            if a.shape != b.shape or not np.array_equal(a.view(np.uint8), b.view(np.uint8)):
                raise ChunkError(f"{name}: crop values differ from the parent window")


DERIVED_PRODUCTS = REPO / "compiler" / "terms" / "derived_products.json"


def crop_terms_status() -> dict:
    """CITY-1: the reviewed rule 'a window crop of a listed product inherits its terms' (compiler/terms/
    derived_products.json). Until the rule is accepted there, crops are LOCAL-PROOF and the site is not publishable."""
    try:
        doc = json.loads(DERIVED_PRODUCTS.read_text())
    except (OSError, ValueError):
        return {"rule": None, "status": "LOCAL-PROOF (no derived-products table)", "publishable": False}
    acc = (doc.get("accepted") or {}).get("window_crop")
    if acc and acc.get("decided_by") and acc.get("date"):
        return {"rule": "window_crop", "status": "REVIEWED", "publishable": True, "decided_by": acc["decided_by"]}
    return {"rule": "window_crop", "status": "LOCAL-PROOF (crop rule held: owner question)", "publishable": False}


def owned_buildings(chunks, k, region, rel_dir, *, outside_city=()) -> dict:
    """CITY-1: {feature id: region L2 tile} of the release buildings chunk k owns, by the WEB-2 record rule (the
    representative point of the footprint of the ECEF-quantum geometry in the region frame; the same floats in every chunk
    whose release holds the same quanta). Facade objects follow this rule."""
    from .. import product_formats as pf
    _, fr = region_frame(region)
    out = {}
    for f in pf.read_features(rel_dir):
        if f["class"] != "building":
            continue
        q = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        tri = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        if not len(q) or not len(tri):
            continue
        fp = WB.footprint(site_local(fr, q), tri)
        if fp is None:
            continue
        rp = fp.representative_point()
        if owner_of(chunks, [[rp.x, rp.y]], outside_city=outside_city)[0] == k:
            out[f["feature_id"]] = (int(math.floor(rp.x / GRID_M)), int(math.floor(rp.y / GRID_M)))
    return out


def facade_owners(owned, report, footprints, chunks, region):
    """PAV-1 owns entire pavilions. Every other owned building still needs facade truth."""
    pavilions = {fid for fid, rung in report.get("walls_rung", {}).items() if rung == "pavilion"}
    if pavilions.intersection(footprints) or set(owned) - pavilions - set(footprints):
        raise ChunkError("owned buildings and facade truth disagree")
    result = {fid: tile for fid, tile in owned.items() if fid not in pavilions}
    # Without a partition, retain the visual footprint assignment used by the
    # district writer. Across cores, keep the ECEF ownership point and its tile
    # together, even for a central chunk with the same frame as the region.
    if (len(chunks) == 1 and chunks[0]["box_mm"] == region["bbox_mm"]
            and tuple(chunks[0]["core"]) == (-math.inf, -math.inf, math.inf, math.inf)):
        from ..instr.facade_file import tile_of
        if result.keys() != footprints.keys():
            raise ChunkError("whole-region facade truth and ownership differ")
        return {fid: tile_of(footprints[fid]) for fid in result}
    return result


def facade_used_mats(truth_dir, fids: set) -> set:
    doc = json.loads((Path(truth_dir) / "truth.json").read_text())
    return {o["mat"] for b in doc["buildings"] if b["fid"] in fids for o in b["out"]}


def subset_truth(src, fids: set, dst) -> int:
    """CITY-1: the facade truth dump restricted to `fids` (same files, same order) -> number of buildings kept"""
    src, dst = Path(src), Path(dst)
    doc = json.loads((src / "truth.json").read_text())
    IN = np.fromfile(src / "in.f64", "<f8")
    P = np.fromfile(src / "outP.f64", "<f8")
    N = np.fromfile(src / "outN.f64", "<f8")
    UV = np.fromfile(src / "outUV.f64", "<f8")
    T = np.fromfile(src / "outT.u32", "<u4")
    nv = sum(o["nv"] for b in doc["buildings"] for o in b["out"])
    if nv == 0 or len(P) != 3 * nv or len(N) != 3 * nv or len(UV) % nv:
        raise ChunkError("facade truth streams do not match its index")
    uvw = len(UV) // nv
    parts = {"in": [], "P": [], "N": [], "UV": [], "T": []}
    o_in = o_v = o_t = 0
    keep = []
    for b in doc["buildings"]:
        n_in = 9 * (sum(sg["ntri"] for sg in b["segs"]) + b["nrw"] + b["nrr"])
        bv = sum(o["nv"] for o in b["out"])
        bt = sum(o["nt"] for o in b["out"])
        if b["fid"] in fids:
            keep.append(b)
            parts["in"].append(IN[o_in:o_in + n_in])
            parts["P"].append(P[3 * o_v:3 * (o_v + bv)])
            parts["N"].append(N[3 * o_v:3 * (o_v + bv)])
            parts["UV"].append(UV[uvw * o_v:uvw * (o_v + bv)])
            parts["T"].append(T[3 * o_t:3 * (o_t + bt)])
        o_in, o_v, o_t = o_in + n_in, o_v + bv, o_t + bt
    if o_in != len(IN) or 3 * o_t != len(T):
        raise ChunkError("facade truth streams not consumed")
    dst.mkdir(parents=True, exist_ok=True)
    for key, fn, dt in (("in", "in.f64", "<f8"), ("P", "outP.f64", "<f8"), ("N", "outN.f64", "<f8"),
                        ("UV", "outUV.f64", "<f8"), ("T", "outT.u32", "<u4")):
        (np.concatenate(parts[key]) if parts[key] else np.zeros(0, dt)).astype(dt).tofile(dst / fn)
    (dst / "truth.json").write_text(json.dumps(dict(doc, buildings=keep), separators=(",", ":")))
    return len(keep)


def frame_gl(region: dict, creg: dict):
    """CITY-1: the rigid chunk-level -> region-level map in glTF axes (x east, y up, z -north) as a three.js Matrix4 array
    (column-major, 16 numbers); None when the chunk frame is the region frame"""
    _, fr = region_frame(region)
    _, fc = region_frame(creg)
    if tuple(fc.origin_q) == tuple(fr.origin_q) and tuple(fc.basis_hex) == tuple(fr.basis_hex):
        return None
    M, t = frame_map(fc, fr)
    Pm = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
    G, tg = Pm @ M @ Pm.T, Pm @ t
    m4 = np.eye(4)
    m4[:3, :3], m4[:3, 3] = G, tg
    return [float(v) for v in m4.T.ravel()]


def _apply_frame(frame, p):
    m4 = np.asarray(frame, np.float64).reshape(4, 4).T
    return np.asarray(p, np.float64) @ m4[:3, :3].T + m4[:3, 3]


def facade_objects(fplan, owned: dict, rel_dir, deny, cd: Path, frame, log=print) -> dict:
    """CITY-1: the INSTR-3 facade objects of the buildings this chunk owns, one per REGION L2 tile, records in the chunk
    frame (frame = their placement in the site), checked by the INSTR-3 identity and quantisation checks against the owned
    subset of the truth dump. -> {(tx, ty): store record with the object bytes}"""
    import shapely
    from . import facades as FC
    from ..instr import facade_file as F
    if not owned:
        return {}
    sub = cd / "truth_owned"
    n = subset_truth(cd / "truth", set(owned), sub)
    if n != len(owned):
        raise ChunkError("an owned building has no facade truth record")
    obj = FC.Plan.__new__(FC.Plan)
    obj.truth_dir = sub
    obj.buildings, obj.lib = F.load_truth(sub)
    obj.ids = FC.stable_ids(rel_dir, set(owned))
    # the region tile of each building decides its object (build_chunks groups by the representative point)
    obj.fps = {fid: shapely.Point((tx + 0.5) * GRID_M, (ty + 0.5) * GRID_M) for fid, (tx, ty) in owned.items()}
    try:
        info = obj.write_objects(cd / "fac", deny, set(owned.values()), log)
    except FC.FacadeError as e:
        raise ChunkError(str(e)) from None
    out = {}
    for key, v in sorted(info.items()):
        data = (cd / "fac" / v["file"]).read_bytes()
        bb = np.asarray(v["bbox_gl"], np.float64).reshape(2, 3)
        if frame is not None:
            corners = np.array([[bb[i, 0], bb[j, 1], bb[l, 2]] for i in (0, 1) for j in (0, 1) for l in (0, 1)])
            c = _apply_frame(frame, corners)
            bbox = [float(x) for x in np.floor(c.min(axis=0) * 100) / 100] + \
                [float(x) for x in np.ceil(c.max(axis=0) * 100) / 100]
        else:
            bbox = [float(x) for x in v["bbox_gl"]]
        out[key] = {"data": data, "file": v["file"], "root": v["root"], "raw": v["raw"], "bytes": v["bytes"],
                    "sha256": v["sha256"], "origin": v["origin"], "bbox_gl": bbox, "gpu_bytes": v["gpu_bytes"],
                    "gpu_bytes_f32": v.get("gpu_bytes_f32"), "frame": frame}
    return out




def build_run(region_path, nx, ny, halo_m, work, data_root, py, flags, keep=False, log=print, overlay=(),
              workers: int = 1, hold_paths=(), max_attempts: int = 2, city=None) -> dict:
    """Serialize city preparation, scheduling and cleanup over the shared scratch tree."""
    import contextlib

    city = dict(city or {})
    budget = None
    try:
        with contextlib.ExitStack() as stack:
            if city:
                rate = city.get("disk_rate_bytes_s", RATE_PER_WORKER)
                budget = DiskBudget(work, guard_bytes=guard_band(rate, workers, city.get("poll_s", 5.0)))
                budget.check(MIN_JOB)
                Path(work).mkdir(parents=True, exist_ok=True)
                stack.enter_context(run_lock(work))
            return _build_run(region_path, nx, ny, halo_m, work, data_root, py, flags, keep, log, overlay,
                              workers, hold_paths, max_attempts, city, budget)
    except (OSError, DiskFloor) as exc:
        if city and disk_error(exc):
            raise DiskStop() from exc
        raise


def _build_run(region_path, nx, ny, halo_m, work, data_root, py, flags, keep, log, overlay,
               workers, hold_paths, max_attempts, city, budget):
    """compile + build + convert every chunk; intermediates deleted after conversion. WEB-3: jobs run from a resumable job
    table (work/jobs.json); a rerun of the same plan continues where it stopped (done chunks are kept after their output's
    sha256 is checked). workers > 1 runs that many chunks at once (each heavy step under its own slot lock).
    city (CITY-1, research/places/city1/DESIGN_NOTES.md; None = the WEB-3 run unchanged): dict with
      chunks        explicit chunk list (city plan) instead of the nx x ny grid (snapped here when snap is true)
      outside_city  excluded cores for halo ownership only, covered by the registered region pin
      store         True: chunk stores (<chunk>.o3cs) instead of pickles
      lazy          True: crops / OSM extract / shore cells made inside the job (checked against the plan) and deleted
      osm_margin_m  OSM cut to the chunk box + margin by element bounds (osm_precrop), e.g. 500
      facade_truth  True: the adapter runs under facade_dump --continue; facade objects per region L2 tile in the store
      denylist      denylist path (facade text gate)
      signals       True: SIGTERM/SIGINT stop the run (steps stopped, jobs released, exit with ChunkError)
      mem_job_mb, mem_reserve_mb, mem_floor_mb, threads_per_job, load_aware, disk_requests, disk_rate_bytes_s
      version_lock  True: the plan digest includes the code version (a table of other code is refused)"""
    region = json.loads(Path(region_path).read_text())
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    if city.get("signals") or city.get("renice"):
        try:
            os.nice(max(0, 19 - os.nice(0)))           # CITY-1: the scheduler and its in-process conversion run at nice 19
        except OSError:
            pass
    if city.get("chunks") is not None:
        chunks = [dict(c) for c in city["chunks"]]
        if city.get("snap", True):
            chunks = snap_edges(region, chunks, Path(data_root))
    else:
        chunks = snap_edges(region, plan_grid(region, nx, ny, halo_m), Path(data_root))
    outside_city = city.get("outside_city", ())
    check_unique([*chunks, *outside_city])
    rel_inputs = Path(work).resolve().relative_to(Path(data_root).resolve()).as_posix() + "/inputs"
    lazy = bool(city.get("lazy"))
    osm_docs = osm_precrop(region, chunks, Path(data_root), work / "osm", city["osm_margin_m"], budget=budget) \
        if city.get("osm_margin_m") else {}
    cregs, products = [], []
    cache, ckey = work / "inputs_plan.json", None
    if lazy:                                              # CITY-1: a restart does not re-cut 1,400 chunks (hours)
        ckey = hashlib.sha256(json.dumps({
            "region": region, "chunks": chunks, "rel": rel_inputs, "osm_margin_m": city.get("osm_margin_m"),
            "inputs": {k: sha256_file(Path(data_root) / v["path"]) for k, v in sorted(region["inputs"].items())
                       if isinstance(v, dict) and v.get("path") and (Path(data_root) / v["path"]).is_file()},
            "code": sha256_file(Path(__file__))}, sort_keys=True, default=str).encode()).hexdigest()
        if cache.is_file():
            doc = json.loads(cache.read_text())
            if doc.get("key") == ckey:
                cregs, products = doc["cregs"], [tuple(x) for x in doc["products"]]
    if not cregs:
        for c in chunks:
            if budget:
                budget.check(MIN_JOB)
            cr, pr = chunk_region(region, c, Path(data_root), rel_inputs, load_osm_doc(osm_docs.get(c["name"])))
            if lazy:                                      # CITY-1: only the sha256 is kept until the job runs
                verify_crops(region, c, cr, Path(data_root))
                shutil.rmtree(Path(data_root) / rel_inputs / c["name"], ignore_errors=True)
            cregs.append(cr)
            products += pr
        if lazy:
            atomic_write(cache, json.dumps({"key": ckey, "cregs": cregs, "products": products}).encode(), budget=budget)
    overlay = list(overlay)
    plan = {"region": json.loads(Path(region_path).read_text()), "chunks": chunks, "flags": flags, "halo_m": halo_m,
            "overlay": {o: sha256_file(REPO / o) for o in overlay}}
    if city:
        plan["city"] = {k: v for k, v in city.items() if k in ("store", "lazy", "osm_margin_m", "facade_truth")}
    if city.get("version_lock"):
        plan["code"] = code_version(overlay)
        log(f"city pinned HEAD {plan['code']['head']}")
    digest = hashlib.sha256(json.dumps(plan, sort_keys=True, default=str).encode()).hexdigest()
    requests = city.get("disk_requests", {c["name"]: MIN_JOB for c in chunks})
    table = JobTable(work / "jobs.json", max_attempts=max_attempts, log=log, budget=budget, requests=requests)
    table.init([c["name"] for c in chunks], digest)
    tmp = work / "tmp"
    tmp.mkdir(exist_ok=True)
    if city:                                              # CITY-1: steps of a killed scheduler, before their repo goes
        for pf in sorted(tmp.glob("*.step.json")):
            n = kill_orphans(pf)
            if n:
                log(f"{pf.name}: stopped {n} processes left by an earlier run")
    if budget:
        budget.check(MIN_JOB)
    repo = scratch_repo(work, products, overlay)
    byname = {c["name"]: k for k, c in enumerate(chunks)}
    deny = None
    if city.get("facade_truth"):
        from .zone import Zone
        _, fr = region_frame(region)
        _, deny = Zone.load(city.get("denylist") or str(Path(data_root) / "private" / "denylist.json"), region, fr.digest)

    def one(name, token, stop):
        k = byname[name]
        c, cr = chunks[k], cregs[k]
        if stop.is_set():
            raise JobStopped()
        ctmp = tmp / name
        cd = work / name
        if city:                                          # CITY-1: a step of an earlier (killed) scheduler is ours: stop it
            kill_orphans(tmp / f"{name}.step.json")
        ctmp.mkdir(exist_ok=True)
        env = {"O3E_TEST_TMP": str(ctmp), "TMPDIR": str(ctmp)}
        heavy = HEAVY if workers == 1 else [x if x != "/tmp/o3e-heavy.lock" else f"/tmp/o3e-heavy-web.{k % workers}.lock"
                                            for x in HEAVY]
        pidf = (tmp / f"{name}.step.json") if city else None
        st_c, st_b, ok = {}, {}, []
        try:
            table.check_disk(0, token)
            if lazy:
                cr2, _ = chunk_region(region, c, Path(data_root), rel_inputs, load_osm_doc(osm_docs.get(name)))
                if cr2 != cr:
                    raise ChunkError("the chunk's inputs differ from the plan (crop or OSM extract changed)")
            reuse = (cd / "region.json").is_file() and json.loads((cd / "region.json").read_text()) == cr and \
                (cd / "compile/releases").is_dir() and (cd / "compile.log").is_file() and \
                '"status": "OK"' in (cd / "compile.log").read_text()
            if not reuse:                                 # resume: a finished compile of the same chunk region is kept
                if cd.exists():
                    shutil.rmtree(cd)
                cd.mkdir()
                region_bytes = (json.dumps(cr, indent=1) + "\n").encode()
                table.check_disk(len(region_bytes), token)
                atomic_write(cd / "region.json", region_bytes)
                tc = run_cmd(heavy + [py, "-I", "-B", "compiler", "compile-region", "--region", str(cd / "region.json"),
                                      "--out", str(cd / "compile")], repo, cd / "compile.log", env, st_c, stop, pidf)
            else:
                tc = json.loads((cd / "compile.log").read_text().strip().splitlines()[-1]).get("wall_s")
                for d in ("build", "truth", "truth_owned", "fac"):
                    shutil.rmtree(cd / d, ignore_errors=True)
            if stop.is_set():
                raise JobStopped()
            rels = sorted((cd / "compile/releases").iterdir())
            if len(rels) != 1:
                raise ChunkError("expected one release per chunk")
            route = make_route(rels[0], cr, c["core"], cd / "route.json")
            adapter = ["compiler/adapters/beamng/run.py"] if not city.get("facade_truth") else \
                ["compiler/instr/facade_dump.py", "--continue", str(cd / "truth")]
            table.check_disk(0, token)
            tb = run_cmd(heavy + [py, "-I", "-B"] + adapter + ["build", "--release", str(rels[0]),
                                                              "--out", str(cd / "build"), "--route", str(route)]
                         + chunk_flags(flags, cr, data_root), repo, cd / "build.log", env, st_b, stop, pidf)
            t1 = time.time()
            fplan, owned, used = None, {}, set()
            if city.get("facade_truth"):
                from . import facades as FC
                try:
                    fplan = FC.Plan(cd / "truth", cd / "build", rels[0], log)
                except FC.FacadeError as e:
                    raise ChunkError(str(e)) from None
                owned = owned_buildings(chunks, k, region, rels[0], outside_city=outside_city)
                owned = facade_owners(owned, WB._json(cd / "build/build_report.json"), fplan.fps, chunks, region)
                used = facade_used_mats(cd / "truth", set(owned))
            if stop.is_set():
                raise JobStopped()
            table.check_disk(0, token)
            conv = convert(chunks, k, region, cr, rels[0], cd / "build", work / "texcache", facades=fplan,
                           extra_mats=sorted(used), outside_city=outside_city)
            conv["attribution"] = attribution(repo, py, rels[0], cd / "region.json", data_root, cd / "build", cd, env,
                                              chunk_flags(flags, cr, data_root))
            objects = {}
            if fplan is not None:
                objects = facade_objects(fplan, owned, rels[0], deny, cd, frame_gl(region, cr), log)
            tv = round(time.time() - t1, 1)
            sizes = {"compile_bytes": _du(cd / "compile"), "build_bytes": _du(cd / "build")}
            if stop.is_set():
                raise JobStopped()
            if city.get("store"):
                from .stream import sections_from_owned
                from .store import write_store
                out = work / f"{name}.o3cs"
                def before_write(n):
                    if stop.is_set():
                        raise JobStopped()
                    table.check_disk(n, token)

                write_store(out, sections_from_owned(conv, fplan.mats if fplan is not None else (), used, objects),
                            check=before_write)
                sizes["store_bytes"] = out.stat().st_size
            else:
                out = work / f"{name}.owned.pkl"
                data = pickle.dumps(conv, protocol=5)
                table.check_disk(len(data), token)
                atomic_write(out, data)
            res = {"compile_s": tc, "build_s": tb, "convert_s": tv, **sizes,
                   "compile_peak_rss_mb": st_c.get("peak_rss_mb"), "build_peak_rss_mb": st_b.get("peak_rss_mb"),
                   "box_km2": round((c["box_mm"][2] - c["box_mm"][0]) * (c["box_mm"][3] - c["box_mm"][1]) / 1e12, 4),
                   "kept_tris": conv["kept_tris"], "dropped_tris": conv["dropped_tris"],
                   "owned_buildings_clipped": conv["owned_buildings_clipped"]}
            if fplan is not None:
                res["facade_objects"] = len(objects)
                res["facade_buildings"] = len(owned)
            if budget:
                res["sampled_peak_bytes"] = budget.peaks.get(name, 0)
            log(f"{name}: {res}")
            ok.append(True)
            return out, res
        finally:
            # success: every temporary goes (WEB-3: compile and build). CITY-1 on failure or release: build, truth and
            # objects go; the compile is kept for the next attempt (reused only if the chunk region is the same)
            done_ok = bool(ok)
            if not keep:
                for d in ("compile", "build", "truth", "truth_owned", "fac"):
                    if (done_ok and (city or d in ("compile", "build"))) or (city and not done_ok and d != "compile"):
                        shutil.rmtree(cd / d, ignore_errors=True)
            if lazy:
                shutil.rmtree(Path(data_root) / rel_inputs / name, ignore_errors=True)
            shutil.rmtree(ctmp, ignore_errors=True)

    stop_ev, sig_state, old_h = None, {}, {}
    if city.get("signals"):
        import signal
        import threading
        stop_ev = threading.Event()
        if threading.current_thread() is threading.main_thread():
            def handler(signum, _frame):
                sig_state.setdefault("signal", signum)
                stop_ev.set()
            for sg in (signal.SIGTERM, signal.SIGINT):
                old_h[sg] = signal.signal(sg, handler)
    try:
        summ = run_jobs(table, one, workers=workers, hold_paths=hold_paths, log=log, stop_event=stop_ev,
                        **({"mem_job_mb": city.get("mem_job_mb", 4500.0), "mem_reserve_mb": city.get("mem_reserve_mb", 6000.0),
                            "mem_floor_mb": city.get("mem_floor_mb"), "threads_per_job": city.get("threads_per_job", 2.0),
                            "load_fn": (lambda: os.getloadavg()[0]) if city.get("load_aware") else None,
                            "poll_s": city.get("poll_s", 5.0)} if city else {}))
    finally:
        if old_h:
            import signal
            for sg, h in old_h.items():
                signal.signal(sg, h)
    shutil.rmtree(repo)
    shutil.rmtree(tmp, ignore_errors=True)
    doc = table.read()
    if summ.get("status") == "disk_floor":
        raise DiskStop()
    if sig_state:
        raise ChunkError(f"stopped by signal {sig_state['signal']}: {summ} (rerun the same command to resume)")
    if summ["done"] != len(chunks):
        raise ChunkError(f"chunk run incomplete: {summ} (rerun the same command to resume; see {table.path})")
    timing = {n: doc["jobs"][n]["result"] for n in (c["name"] for c in chunks)}
    meta = {"region": str(region_path), "grid": [nx, ny], "halo_m": halo_m, "chunks": chunks, "timing": timing,
            "flags": flags, "products": products, "overlay": plan["overlay"], "jobs": summ}
    if city:
        meta["city"] = plan["city"]
        meta["terms"] = crop_terms_status()
    atomic_write(work / "run.json", (json.dumps(meta, indent=1, default=str) + "\n").encode(), budget=budget)
    return meta


def attribution(repo, py, rel_dir, region_path, data_root, build_dir, cd, env, flags=None,
                photo_sections=WB.PHOTO_SECTIONS, photo_fact_sources=WB.PHOTO_FACT_SOURCES) -> dict:
    """attribution.build(distributable=True) run in the scratch copy (its pinned registry snapshot lives there).
    CITY-1: the same acceptance as build_site: accepted photo sections the report holds (their input files named by the
    adapter flags: --waterfront, --pavilion-facts, --plaza-paving), accepted fact-source keys the report declares, and the
    WEB-1 interim usgs_3dep fact-source mapping when the facts use that key. With none of these the call is the WEB-3 call."""
    rp = Path(build_dir) / "build_report.json"
    raw = rp.read_bytes()
    rep = json.loads(raw)
    extra = {}
    present = [x for x in (photo_sections or ()) if WB.scan.section_get(rep, x) is not None]
    if present:
        fl = list(flags or ())
        by_flag = {"waterfront": "--waterfront", "pavilions.facts": "--pavilion-facts", "plaza_paving": "--plaza-paving"}
        specs = {}
        for x in present:
            f = by_flag.get(x)
            if f is None or f not in fl:
                raise ChunkError(f"accepted section {x} without its input file in the adapter flags")
            specs[x] = fl[fl.index(f) + 1]
        extra["sections"] = specs
    obs_src = (((rep.get("facades") or {}).get("observations") or {}).get("sources") or {})
    keys = [x for x in (photo_fact_sources or ()) if x in obs_src]
    if keys:
        extra["fact_keys"] = keys
    if "usgs_3dep" in json.dumps(rep.get("height_facts") or {}) or "usgs_3dep" in obs_src:
        extra["interim"] = WB.INTERIM_FACT_SOURCES
    code = ("import sys, json; sys.path.insert(0, '.'); from pathlib import Path; from compiler import attribution as A\n"
            "rel, reg, dr, bd, out = map(Path, sys.argv[1:6]); rp = bd / 'build_report.json'; raw = rp.read_bytes();"
            " rep = json.loads(raw)\n"
            "doc = A.build(rel, reg, dr, texture_sets=A.texture_sets_from_report(rp, rep),"
            " facts=A.facts_from_report(rp, (raw, rep)), distributable=True)\n"
            "out.write_text(json.dumps(doc, sort_keys=True, default=str))\n")
    if extra:
        code = ("import sys, json, tempfile; sys.path.insert(0, '.'); from pathlib import Path; from compiler import attribution as A\n"
                "rel, reg, dr, bd, out, ex = map(Path, sys.argv[1:7]); rp = bd / 'build_report.json'; raw = rp.read_bytes();"
                " rep = json.loads(raw); ex = json.loads(ex.read_text()); kw = {}\n"
                "if 'sections' in ex: kw['sections'] = A.sections_from_report(rep, ex['sections'])\n"
                "if 'fact_keys' in ex: kw['accept_fact_sources'] = tuple(ex['fact_keys'])\n"
                "if 'interim' in ex:\n"
                "    rules = json.loads(A.RULES_PATH.read_text())\n"
                "    for k, v in ex['interim'].items():\n"
                "        if k in rules['fact_sources']: raise SystemExit('interim mapping now reviewed')\n"
                "        rules['fact_sources'][k] = v\n"
                "    fh = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(rules, fh); fh.close()\n"
                "    kw['rules_path'] = Path(fh.name)\n"
                "doc = A.build(rel, reg, dr, texture_sets=A.texture_sets_from_report(rp, rep),"
                " facts=A.facts_from_report(rp, (raw, rep)), distributable=True, **kw)\n"
                "out.write_text(json.dumps(doc, sort_keys=True, default=str))\n")
        (cd / "attribution_args.json").write_text(json.dumps(extra, sort_keys=True))
    run_cmd(["nice", "-n", "19", py, "-I", "-B", "-c", code, str(rel_dir), str(region_path), str(data_root),
             str(build_dir), str(cd / "attribution.json")] + ([str(cd / "attribution_args.json")] if extra else []),
            repo, cd / "attribution.log", env)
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
           log=print, privacy_zone="off") -> dict:
    """one site from the owned geometry of every chunk (build.assemble: same tiles, zone rule and scans as build_site).
    privacy_zone (WEB-4): "off" (default, no zone geometry; denylist text rule only) or "on" (WEB-2 zone)."""
    from .zone import Zone
    work = Path(work)
    meta, parts = load_run(work)
    region = json.loads(Path(region_path).read_text())
    _, fr = region_frame(region)
    if privacy_zone not in ("off", "on") or (privacy_zone == "off" and zone_edge != "blend"):
        raise ChunkError("privacy_zone must be off or on; zone options need on")
    zone, deny = Zone.load(denylist_path, region, fr.digest)
    if privacy_zone == "off":
        zone = Zone(None)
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


def chunk_safe_flags(data_root: Path, stable_seed: bool = False) -> list:
    """the adapter flag set used for the chunk proof: every look option that needs no id-bound derived input and no
    route corridor (facade observations, building shapes, roof elements, height facts, pavilion order, tree evidence and
    OSM furniture are left out: see the design notes)"""
    d = Path(data_root)
    return ["--materials", str(d / "raw/materials"), "--facades", "midatlantic_rowhouse", "--facade-scale",
            "--road-look", "granite_curb", "--daylight", "--material-library", str(d / "raw/materials_new_2026-12-09"),
            "--brick-tint-bounds", "--facade-order", "--us-markings",
            str(d / "raw/osm_fellspoint_north_2026-12-08/overpass.json"), "--level", "o3e_web2_chunk", "--no-zip"] + \
        (["--facade-stable-seed"] if stable_seed else [])           # WEB-3 (opt-in): grid-independent facades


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


def material_class(mat: str) -> str:
    if mat.startswith(WB.EDGE_GROUND_PREFIX):
        return "ground"
    if mat.startswith(("o3e_v_tree", "o3e_v_bark")):
        return "tree"
    return "building_and_other"


def tolerance_match(ra, rb, tol_cm=1, probe=4) -> np.ndarray:
    """bool per row of rb: a row of ra with the same material whose sorted vertices all lie within tol_cm (per coordinate,
    rows in cm). Candidates by centroid cell (tol_cm grid, 27 neighbours, up to `probe` per cell); an underestimate when
    the vertex sort order differs between the two (near-equal x)."""
    out = np.zeros(len(rb), bool)
    if not len(ra) or not len(rb):
        return out
    P = np.array([1000003, 2654435761, 40503, 97], np.int64)

    def cells(rows):
        c = rows[:, 1:].reshape(-1, 3, 3).mean(axis=1)
        return np.floor(c / tol_cm).astype(np.int64)

    def key(code, c):
        return code * P[0] + c[:, 0] * P[1] + c[:, 1] * P[2] + c[:, 2] * P[3]

    ka = key(ra[:, 0], cells(ra))
    o = np.argsort(ka, kind="stable")
    ka, va = ka[o], ra[o, 1:]
    cb = cells(rb)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                todo = np.nonzero(~out)[0]
                if not len(todo):
                    return out
                k = key(rb[todo, 0], cb[todo] + np.array([dx, dy, dz]))
                pos = np.searchsorted(ka, k)
                for j in range(probe):
                    q = np.minimum(pos + j, len(ka) - 1)
                    ok = (pos + j < len(ka)) & (ka[q] == k)
                    ok &= np.abs(va[q] - rb[todo, 1:]).max(axis=1) <= tol_cm
                    out[todo[ok]] = True
    return out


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
    # WEB-3: frame-free facade signatures (present when both runs recorded them)
    if all("facade" in p["recs"] for p in pa + pb):
        A, B = {}, {}
        for p in pa:
            for kk, v in p["recs"]["facade"].items():
                A.setdefault(kk, []).extend(v)
        for p in pb:
            for kk, v in p["recs"]["facade"].items():
                B.setdefault(kk, []).extend(v)
        common = sorted(set(A) & set(B))

        def close(x, y):
            return [d for d, _ in x] == [d for d, _ in y] and all(
                len(a) == len(b) and (not a or float(np.max(np.abs(np.subtract(a, b)))) <= 0.01)
                for (_, a), (_, b) in zip(x, y))
        dec = sum(1 for kk in common if [d for d, _ in A[kk]] == [d for d, _ in B[kk]])
        num = sum(1 for kk in common if close(A[kk], B[kk]))
        out["facades"] = {"single": len(A), "chunked": len(B), "common": len(common), "same_decisions": dec,
                          "same_decisions_and_numbers_1cm": num,
                          "pct_same_decisions": round(100.0 * dec / max(len(common), 1), 2),
                          "pct_same_1cm": round(100.0 * num / max(len(common), 1), 2)}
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
    # WEB-3: the same split by material class, and a per-vertex 1 cm tolerance match (separates frame jitter at the 1 cm
    # rounding boundary from real differences)
    inv_c = {v: k for k, v in codes.items()}
    cls_u = np.array([material_class(inv_c[c]) for c in u[:, 0]])
    by = {}
    for name in sorted(set(cls_u.tolist())):
        sel = cls_u == name
        by[name] = {"single": int(ca[sel].sum()), "chunked": int(cb[sel].sum()),
                    "matched_1cm_grid": int(np.minimum(ca, cb)[sel].sum()),
                    "pct_matched_1cm_grid": round(100.0 * float(np.minimum(ca, cb)[sel].sum()) / max(int(ca[sel].sum()), 1), 2)}
    tol = tolerance_match(ra, rb, 1)
    cls_b = np.array([material_class(inv_c[c]) for c in range(len(inv_c))])[rb[:, 0]] if len(rb) else np.zeros(0, str)
    for name in by:
        sel = cls_b == name
        by[name]["chunked_with_a_single_triangle_within_1cm"] = int(tol[sel].sum())
        by[name]["pct_within_1cm"] = round(100.0 * float(tol[sel].sum()) / max(int(sel.sum()), 1), 2)
    out["l2_triangles"]["pct_matched_1cm_grid"] = round(100.0 * out["l2_triangles"]["matched"] / max(len(ra), 1), 2)
    out["l2_triangles"]["pct_chunked_within_1cm"] = round(100.0 * float(tol.sum()) / max(len(rb), 1), 2)
    out["l2_triangles_by_class"] = by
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
