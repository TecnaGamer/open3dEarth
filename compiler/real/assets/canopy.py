"""M3-V offline derivation: canopy height model -> individual trees and pole candidates (vegetation.json + sidecar).

Same role as PC-1 (pointcloud.py -> deck_fits.json): the compiler never runs PDAL; it reads the derived document as a
pinned input (kind veg_obs). Design: compiler/real/DESIGN_M3V.md.

Sources:
  nl  AHN4 class 1 (unclassified; contains vegetation, street furniture, cars) max-z per 0.5 m cell minus AHN4 DTM 0.5 m.
      GeoTiles sub-tiles are trimmed to their half-open core (20 m overlap); cells outside every core = NO DATA.
  no  Hoydedata DOM 1 m minus DTM 1 m (no classes: every elevated object is in the CHM; buildings are removed at compile
      time by the scene footprints; flat crowns are rejected here as structures).
Detection (all integer mm arithmetic, deterministic):
  smoothed CHM s = [1 2 1]^T [1 2 1] / 16; unique key = s * 2^23 + tie (raster order); a cell is a treetop iff s >= 3 m and
  key == max of key over a square window of half-width r(h) = clamp(h / 10, 1.5 m, 4 m) (crown spacing ESTIMATE);
  crowns by descending-height flooding (a cell joins its tallest labelled 4-neighbour seed while chm >= max(2 m, 0.5 h)
  and within 10 m of the seed); poles (point cloud only): crown area <= 2 m^2, h >= 4 m, ring 2.0-2.5 m < 0.3 h.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from ... import canon

CANOPY_VERSION = "canopy@2"     # @2 (M3-V2): + chm_grid (1 m max CHM) for height sampling at registry objects
CHM_GRID_MM = 1000
CHM_NODATA = 65535
TIE_BITS = 23


@dataclass(frozen=True)
class DetectParams:
    min_tree_mm: int = 3000             # BNE vegetation.py TREE_MIN_M = 3 (algorithmic reference); ESTIMATE
    crown_floor_mm: int = 2000          # canopy cells below this are not crown
    crown_rel_permille: int = 400       # a crown cell must reach 0.4 x its seed height
    max_crown_radius_mm: int = 10000
    win_div: int = 8                    # treetop window half-width clamp(h/8, 2 m, 5 m) (ESTIMATE; no truth on disk)
    win_min_mm: int = 2000
    win_max_mm: int = 5000
    dtm_fill_mm: int = 10000            # nl: DTM voids within this distance of ground cells are filled (INFERRED)
    pole_min_mm: int = 4000
    pole_max_area_mm2: int = 2_000_000
    pole_ring_in_mm: int = 2000
    pole_ring_out_mm: int = 2500
    pole_ring_rel_permille: int = 300
    flat_min_area_mm2: int = 20_000_000  # DOM only: crowns this large AND this smooth are structures, not trees
    flat_max_rough_mm: int = 250


@dataclass
class Grid:
    x0_mm: int        # west edge
    y1_mm: int        # north edge
    res_mm: int
    nx: int
    ny: int

    def centre(self, r, c):
        return self.x0_mm + (c * 2 + 1) * self.res_mm // 2, self.y1_mm - (r * 2 + 1) * self.res_mm // 2


def _shift_max(a: np.ndarray, k: int, axis: int, fill) -> np.ndarray:
    out = a.copy()
    n = a.shape[axis]
    for d in range(1, k + 1):
        if d >= n:
            break
        sl_dst = [slice(None)] * 2
        sl_src = [slice(None)] * 2
        sl_dst[axis], sl_src[axis] = slice(0, n - d), slice(d, n)
        np.maximum(out[tuple(sl_dst)], a[tuple(sl_src)], out=out[tuple(sl_dst)])
        sl_dst[axis], sl_src[axis] = slice(d, n), slice(0, n - d)
        np.maximum(out[tuple(sl_dst)], a[tuple(sl_src)], out=out[tuple(sl_dst)])
    return out


def max_filter(a: np.ndarray, k: int, fill=-1) -> np.ndarray:
    """Square (2k+1)^2 running maximum (separable, exact for integers)."""
    return _shift_max(_shift_max(a, k, 0, fill), k, 1, fill)


def smooth(chm: np.ndarray) -> np.ndarray:
    p = np.pad(chm.astype(np.int64), 1, mode="edge")
    w = np.array([1, 2, 1], np.int64)
    s = np.zeros_like(chm, dtype=np.int64)
    for i in range(3):
        for j in range(3):
            s += w[i] * w[j] * p[i:i + chm.shape[0], j:j + chm.shape[1]]
    return s // 16


def detect(chm_mm: np.ndarray, valid: np.ndarray, grid: Grid, P: DetectParams, poles: bool, flat_filter: bool) -> dict:
    """chm_mm int64 (ny, nx); valid bool. Returns {'trees': [...], 'stats': {...}} (deterministic)."""
    ny, nx = chm_mm.shape
    if ny * nx >= 2 ** TIE_BITS:
        raise ValueError("grid too large for the tie-break key")
    chm = np.where(valid, np.maximum(chm_mm, 0), 0).astype(np.int64)
    s = smooth(chm)
    s[~valid] = 0
    tie = (ny * nx - 1 - np.arange(ny * nx, dtype=np.int64)).reshape(ny, nx)
    key = s * (2 ** TIE_BITS) + tie
    is_max = np.zeros((ny, nx), bool)
    win = np.clip(s // P.win_div, P.win_min_mm, P.win_max_mm)
    kpx = np.rint(win / grid.res_mm).astype(np.int64)
    cand = (s >= P.min_tree_mm) & valid
    for k in sorted(set(kpx[cand].tolist())):
        mf = max_filter(key, int(k))
        sel = cand & (kpx == k)
        is_max |= sel & (key == mf)
    seeds = np.flatnonzero(is_max.ravel())
    seeds = seeds[np.argsort(-key.ravel()[seeds], kind="stable")]
    nseed = len(seeds)
    # crown flooding in descending key order
    flat_chm = chm.ravel()
    canopy = np.flatnonzero((chm.ravel() >= P.crown_floor_mm) & valid.ravel())
    order = canopy[np.argsort(-key.ravel()[canopy], kind="stable")].tolist()
    label = np.full(ny * nx, -1, np.int64)
    label[seeds] = np.arange(nseed)
    lab = label.tolist()
    chl = flat_chm.tolist()
    seed_h = flat_chm[seeds].tolist()
    seed_r, seed_c = (seeds // nx).tolist(), (seeds % nx).tolist()
    rel = P.crown_rel_permille
    maxr2 = (P.max_crown_radius_mm // grid.res_mm) ** 2
    floor = P.crown_floor_mm
    for p in order:
        if lab[p] != -1:
            continue
        r, c = divmod(p, nx)
        best, bh = -1, -1
        for q in ((p - nx) if r > 0 else -1, (p + nx) if r < ny - 1 else -1, (p - 1) if c > 0 else -1,
                  (p + 1) if c < nx - 1 else -1):
            if q >= 0:
                lq = lab[q]
                if lq >= 0 and (seed_h[lq] > bh or (seed_h[lq] == bh and lq < best)):
                    best, bh = lq, seed_h[lq]
        if best < 0:
            continue
        h = chl[p]
        if h * 1000 < max(floor * 1000, rel * bh):
            continue
        if (r - seed_r[best]) ** 2 + (c - seed_c[best]) ** 2 > maxr2:
            continue
        lab[p] = best
    label = np.array(lab, np.int64)
    m = label >= 0
    L = label[m]
    area_px = np.bincount(L, minlength=nseed)
    hmax = np.zeros(nseed, np.int64)
    np.maximum.at(hmax, L, flat_chm[m])
    s1 = np.bincount(L, weights=flat_chm[m].astype(np.float64), minlength=nseed)
    s2 = np.bincount(L, weights=flat_chm[m].astype(np.float64) ** 2, minlength=nseed)
    idx = np.flatnonzero(m)
    cr = np.bincount(L, weights=(idx // nx).astype(np.float64), minlength=nseed)
    cc = np.bincount(L, weights=(idx % nx).astype(np.float64), minlength=nseed)
    res2 = grid.res_mm * grid.res_mm
    trees, stats = [], {"seeds": nseed, "poles": 0, "rejected_flat": 0, "trees": 0}
    ring_in = P.pole_ring_in_mm // grid.res_mm
    ring_out = P.pole_ring_out_mm // grid.res_mm
    for i in range(nseed):
        sr, sc = seed_r[i], seed_c[i]
        a = int(area_px[i])
        mean = s1[i] / a
        rough = int(round(max(s2[i] / a - mean * mean, 0.0) ** 0.5))
        h = int(hmax[i])
        area_mm2 = a * res2
        cls = "tree"
        if flat_filter and area_mm2 >= P.flat_min_area_mm2 and rough < P.flat_max_rough_mm:
            stats["rejected_flat"] += 1
            continue
        x, y = grid.centre(sr, sc)
        gx = grid.x0_mm + int(round((cc[i] / a + 0.5) * grid.res_mm))
        gy = grid.y1_mm - int(round((cr[i] / a + 0.5) * grid.res_mm))
        trees.append({"key": f"r{sr}c{sc}", "class": cls, "x_mm": x, "y_mm": y, "centroid_mm": [gx, gy],
                      "height_mm": h, "crown_area_mm2": area_mm2,
                      "crown_diameter_mm": int(round(2 * (area_mm2 / np.pi) ** 0.5)), "rough_mm": rough})
        stats["poles" if cls == "pole" else "trees"] += 1
    if poles:
        # thin vertical objects vanish in the smoothed CHM (a 1-cell 10 m pole smooths to 2.5 m): own pass on the RAW
        # CHM: raw local max >= pole_min, small high-part area, empty ring (no crown around it)
        rawkey = chm * (2 ** TIE_BITS) + tie
        kk = max(1, 1000 // grid.res_mm)
        pc = np.flatnonzero((valid & (chm >= P.pole_min_mm) & (rawkey == max_filter(rawkey, kk))).ravel())
        found = []
        for p in pc.tolist():
            sr, sc = divmod(p, nx)
            h = int(flat_chm[p])
            r0, r1 = max(sr - ring_out, 0), min(sr + ring_out + 1, ny)
            c0, c1 = max(sc - ring_out, 0), min(sc + ring_out + 1, nx)
            win_ = chm[r0:r1, c0:c1]
            rr, ccx = np.mgrid[r0:r1, c0:c1]
            cheb = np.maximum(np.abs(rr - sr), np.abs(ccx - sc))
            ring = win_[(cheb >= ring_in) & (cheb <= ring_out)]
            high = int(((win_ * 1000 >= 500 * h) & (cheb < ring_in)).sum()) * res2
            if ring.size and int(ring.max()) * 1000 < P.pole_ring_rel_permille * h and high <= P.pole_max_area_mm2:
                x, y = grid.centre(sr, sc)
                found.append({"key": f"r{sr}c{sc}", "class": "pole", "x_mm": x, "y_mm": y, "centroid_mm": [x, y],
                              "height_mm": h, "crown_area_mm2": high,
                              "crown_diameter_mm": int(round(2 * (high / np.pi) ** 0.5)), "rough_mm": 0})
        near = ring_in * grid.res_mm
        keep = []
        for t in trees:                       # a smoothed 'tree' seed on a pole is the same object
            if any(abs(t["x_mm"] - q["x_mm"]) <= near and abs(t["y_mm"] - q["y_mm"]) <= near
                   and t["crown_area_mm2"] <= 4 * P.pole_max_area_mm2 for q in found):
                stats["trees"] -= 1
                continue
            keep.append(t)
        trees = keep + found
        stats["poles"] = len(found)
    trees.sort(key=lambda t: t["key"])
    stats["canopy_cells"] = int(len(canopy))
    stats["valid_cells"] = int(valid.sum())
    return {"trees": trees, "stats": stats}


# ---- inputs ---------------------------------------------------------------------------------------------------------
def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fill_voids(z: np.ndarray, valid: np.ndarray, steps: int):
    """Bounded void fill: each step, an invalid cell with valid 8-neighbours takes their integer mean (INFERRED)."""
    z = z.copy()
    v = valid.copy()
    for _ in range(steps):
        zp = np.pad(np.where(v, z, 0), 1)
        vp = np.pad(v.astype(np.int64), 1)
        ssum = np.zeros_like(z)
        cnt = np.zeros_like(z)
        for i in range(3):
            for j in range(3):
                if i == 1 and j == 1:
                    continue
                ssum += zp[i:i + z.shape[0], j:j + z.shape[1]]
                cnt += vp[i:i + z.shape[0], j:j + z.shape[1]]
        new = (~v) & (cnt > 0)
        if not new.any():
            break
        z[new] = ssum[new] // cnt[new]
        v = v | new
    return z, v


def read_raster_mm(path: Path, grid: Grid):
    import rasterio
    with rasterio.open(path) as r:
        a = r.read(1).astype(np.float64)
        t = r.transform
        nod = r.nodata
    if (int(round(t.c * 1000)), int(round(t.f * 1000)), int(round(t.a * 1000))) != (grid.x0_mm, grid.y1_mm, grid.res_mm) \
            or a.shape != (grid.ny, grid.nx):
        raise ValueError(f"{path}: raster grid {t} {a.shape} != {grid}")
    valid = np.isfinite(a) & (np.abs(a) < 1e5)
    if nod is not None:
        valid &= a != nod
    return np.where(valid, np.rint(a * 1000), 0).astype(np.int64), valid


def ahn_class1_max(tiles: list, grid: Grid, workdir: Path):
    """Max z (mm) of AHN class-1 points per cell, from GeoTiles sub-tiles trimmed to their cores; plus coverage."""
    import laspy
    from .. import pointcloud as PC
    zmax = np.full(grid.ny * grid.nx, np.iinfo(np.int64).min, np.int64)
    cover = np.zeros((grid.ny, grid.nx), bool)
    x1 = grid.x0_mm + grid.nx * grid.res_mm
    y0 = grid.y1_mm - grid.ny * grid.res_mm
    recs = []
    for t in sorted(tiles):
        t = Path(t)
        with laspy.open(str(t)) as f:
            mins, maxs = f.header.mins, f.header.maxs
        core = PC.geotiles_core_mm(mins[:2], maxs[:2])
        b = (max(core[0], grid.x0_mm), max(core[1], y0), min(core[2], x1), min(core[3], grid.y1_mm))
        recs.append({"laz": str(t), "sha256": _sha(t), "core_mm": list(core)})
        if b[0] >= b[2] or b[1] >= b[3]:
            continue
        out = workdir / (t.stem + ".class1.las")
        pipe = PC.extract_pipeline(t, out, [v / 1000 for v in b], [1], offset_mm=(b[0], b[1]))
        PC.run_pdal(pipe, workdir)
        pts = PC.read_las_mm(out, core=b)
        x, y, z = pts.x, pts.y, pts.z
        col = (x - grid.x0_mm) // grid.res_mm
        row = grid.ny - 1 - (y - y0) // grid.res_mm
        np.maximum.at(zmax, row * grid.nx + col, z)
        c0, c1 = (b[0] - grid.x0_mm) // grid.res_mm, (b[2] - grid.x0_mm) // grid.res_mm
        r0, r1 = (grid.y1_mm - b[3]) // grid.res_mm, (grid.y1_mm - b[1]) // grid.res_mm
        cover[r0:r1, c0:c1] = True
        recs[-1]["points_class1"] = int(len(x))
        out.unlink()
    return zmax.reshape(grid.ny, grid.nx), cover, recs


def chm_grid(chm_mm: np.ndarray, valid: np.ndarray, grid: Grid) -> dict:
    """1 m MAX-aggregated CHM (uint16 cm; 65535 = no data; negative -> 0), zlib + base64, row 0 = north. The max
    keeps 1-cell pole tops. Consumed by assets/instances.py to give registry objects an OBSERVED height."""
    import base64
    import zlib
    f = CHM_GRID_MM // grid.res_mm
    ny, nx = grid.ny // f, grid.nx // f
    a = np.where(valid, np.clip(chm_mm, 0, None), -1).astype(np.int64)[:ny * f, :nx * f]
    a = a.reshape(ny, f, nx, f).max(axis=(1, 3))
    cm = np.where(a < 0, CHM_NODATA, np.minimum((a + 5) // 10, CHM_NODATA - 1)).astype("<u2")
    return {"res_mm": CHM_GRID_MM, "x0_mm": grid.x0_mm, "y1_mm": grid.y1_mm, "nx": nx, "ny": ny,
            "encoding": "zlib(base64) little-endian uint16 cm, row-major from north-west; 65535 = no data",
            "data": base64.b64encode(zlib.compress(cm.tobytes(), 9)).decode("ascii")}


def build(region: dict, data_root: Path, out_dir: Path, workdir: Path, P: DetectParams = DetectParams()) -> dict:
    prof = region.get("profile", "nl")
    if prof == "nl":
        b = region["bbox_rd_mm"]
        grid = Grid(b[0], b[3], 500, (b[2] - b[0]) // 500, (b[3] - b[1]) // 500)
        dtm_spec = region["inputs"]["ahn4_dtm"]
        dtm, dvalid0 = read_raster_mm(data_root / dtm_spec["path"], grid)
        dtm, dvalid = fill_voids(dtm, dvalid0, P.dtm_fill_mm // grid.res_mm)
        tiles = [data_root / t for t in region["params"]["instances_laz_tiles"]]
        workdir.mkdir(parents=True, exist_ok=True)
        zmax, cover, tile_recs = ahn_class1_max(tiles, grid, workdir)
        has = zmax > np.iinfo(np.int64).min
        valid = cover & dvalid
        chm = np.where(has & valid, zmax - dtm, 0)
        det = detect(chm, valid, grid, P, poles=True, flat_filter=False)
        cg = chm_grid(chm, valid, grid)
        inputs = {"tiles": tile_recs, "dtm": {"path": dtm_spec["path"], "sha256": _sha(data_root / dtm_spec["path"])}}
        licence_id = "CC0-1.0 AND CC-BY-4.0"
        attribution = "AHN (Rijkswaterstaat/Het Waterschapshuis); sub-tiling GeoTiles.nl (TU Delft)"
        source = "AHN4 class 1 max-z 0.5 m minus AHN4 DTM 0.5 m"
        nodata = {"no_tile_core_cells": int((~cover).sum()), "dtm_void_cells": int((cover & ~dvalid0).sum()),
                  "dtm_void_cells_after_fill": int((cover & ~dvalid).sum())}
    else:
        b = region["bbox_mm"]
        grid = Grid(b[0], b[3], 1000, (b[2] - b[0]) // 1000, (b[3] - b[1]) // 1000)
        dtm_p = data_root / region["inputs"]["dtm"]["path"]
        dom_p = data_root / region["inputs"]["dom"]["path"]
        dtm, dv = read_raster_mm(dtm_p, grid)
        dom, ov = read_raster_mm(dom_p, grid)
        valid = dv & ov
        det = detect(np.where(valid, dom - dtm, 0), valid, grid, P, poles=False, flat_filter=True)
        cg = chm_grid(np.where(valid, dom - dtm, 0), valid, grid)
        inputs = {"dtm": {"path": str(dtm_p.relative_to(data_root)), "sha256": _sha(dtm_p)},
                  "dom": {"path": str(dom_p.relative_to(data_root)), "sha256": _sha(dom_p)}}
        licence_id = "CC-BY-4.0"
        attribution = "Kartverket, Nasjonal hoydemodell (Hoydedata), CC BY 4.0"
        source = "Hoydedata DOM 1 m minus DTM 1 m (no classes)"
        nodata = {"invalid_cells": int((~valid).sum())}
    doc = {"schema": "o3e.vegetation_obs", "schema_version": 2, "producer": CANOPY_VERSION, "region": region["name"],
           "source": source, "grid": asdict(grid), "params": asdict(P), "nodata": nodata, "stats": det["stats"],
           "height_datum": "CHM = surface - DTM (relative, mm); absolute z is taken from the scene ground at compile",
           "trees": det["trees"], "chm_grid": cg}
    payload = canon.canonical_bytes(doc)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "vegetation.json").write_bytes(payload)
    sha = hashlib.sha256(payload).hexdigest()
    side = {"file": "vegetation.json", "producer": CANOPY_VERSION, "task": "M3-V", "licence_id": licence_id,
            "attribution": attribution, "sha256": sha, "bytes": len(payload), "inputs": inputs,
            "code_digest": canon.digest_bytes(Path(__file__).read_bytes()),
            "note": "derived observation document (trees / pole candidates) for compile input kind veg_obs"}
    (out_dir / "vegetation.json.provenance.json").write_bytes(json.dumps(side, sort_keys=True, indent=1).encode())
    return {"sha256": sha, "stats": det["stats"], "nodata": nodata}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args(argv)
    region = json.loads(Path(a.region).read_bytes())
    print(json.dumps(build(region, Path(a.data_root), Path(a.out), Path(a.work)), sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
