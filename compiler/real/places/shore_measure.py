"""PIER-1 offline measurement: pier deck surfaces and quay-band ground heights from lidar returns
(DESIGN_PIER1.md section 3). The compiler never reads the point cloud; it reads the document this tool writes
(shore_obs.json, sha256 sidecar, pinned in the region).

Grid: the region DEM grid (1 m cells from the bbox NW corner). Water, piers and buildings come from the compiler's own
OSM readers (sources_no.load_osm, sources_no.sea_polygon, shore_surface.osm_piers).
  * Deck, per OSM pier polygon: returns of class 1 or 2 with z in (wl + DECK_CLEAR_M, wl + DECK_MAX_ABOVE_M]; cell
    minima; a grey opening (erosion, then dilation, OPEN_CELLS x OPEN_CELLS) of the minima removes objects smaller than
    the window (cars, small boats, people, railings); a cell is DECK if its minimum lies within DECK_TOL_M of the opening;
    its value is the median of its returns within DECK_TOL_M above the opening. A cell holding class-2 (ground) returns
    is deck with the median of those (the provider's ground classification wins over the filter). Non-deck cells of the pier take the
    median of the deck cells within FILL_R_CELLS when at least FILL_MIN of them exist. A pier is accepted when it has at
    least MIN_DECK_CELLS deck cells and (deck + filled) cells cover at least MIN_COVER of its non-building cells.
    Deck cells far from the pier's robust plane (OUTLIER_*) are dropped first; after acceptance the pier's remaining
    non-building cells take the median of its deck cells (flag 2), so no pier cell is left to the block mean's fill.
    Cells within BRIDGE_CLEAR_M of an OSM bridge way (half its width, 2 m without a tag) are not measured.
  * Quay band: land cells (outside the water, outside accepted piers) within BAND_MAX_M of the water: median and count
    of the class-2 returns in the cell.
--subset even|odd keeps every second return (LAS order) for held-out evaluation; the release document uses all.

Usage (repository root, python -I):
  <venv python> -I -B -c "import sys; sys.path.insert(0, '.'); from compiler.real.places.shore_measure import main; main()"
     --region <region.json> --data-root <data> --laz <tile.laz> --out <dir> [--las <box.las>] [--subset even|odd]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

MEASURE_VERSION = "shore-measure@1"
DECK_CLEAR_M = 0.25
DECK_MAX_ABOVE_M = 4.0
OPEN_CELLS = 7
DECK_TOL_M = 0.15
FILL_R_CELLS = 3
FILL_MIN = 3
MIN_DECK_CELLS = 6
MIN_COVER = 0.5
BAND_MAX_M = 4.0
BRIDGE_CLEAR_M = 0.5
OUTLIER_MIN_M = 0.30
OUTLIER_K = 4.0
DECK_CLASSES = (1, 2)
BAND_CLASSES = (2,)


def _win(a, k, fn, fill):
    from numpy.lib.stride_tricks import sliding_window_view
    p = np.pad(a, k // 2, constant_values=fill)
    return fn(sliding_window_view(p, (k, k)), axis=(2, 3))


def opening(zmin: np.ndarray, k: int = OPEN_CELLS) -> np.ndarray:
    """Grey opening of a cell-minimum raster with missing cells (NaN): erosion = window min of present cells, dilation =
    window max of the eroded cells that exist. NaN where no window holds a value."""
    e = _win(np.where(np.isfinite(zmin), zmin, np.inf), k, np.min, np.inf)
    e = np.where(np.isfinite(e), e, -np.inf)
    d = _win(e, k, np.max, -np.inf)
    return np.where(np.isfinite(d), d, np.nan)


def _cell_median(row, col, z, nx, shape):
    out = np.full(shape, np.nan)
    if not len(z):
        return out
    k = row * nx + col
    o = np.lexsort((z, k))
    k, zz = k[o], z[o]
    u, st, n = np.unique(k, return_index=True, return_counts=True)
    out.flat[u] = np.array([np.median(zz[s:s + m]) for s, m in zip(st, n)])
    return out


def _drop_plane_outliers(val, deck):
    """Deck cells far from the pier's robust plane (|r| > max(OUTLIER_MIN_M, OUTLIER_K x 1.4826 MAD), iterated trimmed
    least squares from the median level) are not deck: on a flat deck these are boats, gangway ends or stacked goods larger than the opening
    window; on a pier with several real levels the MAD is large and nothing is dropped."""
    jj, ii = np.nonzero(deck)
    if len(jj) < 6:
        return deck
    z = val[jj, ii]
    M = np.column_stack([np.ones(len(z)), ii - ii.mean(), jj - jj.mean()])
    r = z - float(np.median(z))                        # robust start: the median level (a least-squares start tilts
    keep = np.abs(r) <= max(OUTLIER_MIN_M, OUTLIER_K * 1.4826 * float(np.median(np.abs(r))))   # toward an end block)
    for _ in range(10):
        coef = np.linalg.lstsq(M[keep], z[keep], rcond=None)[0]
        r = z - M @ coef
        thr = max(OUTLIER_MIN_M, OUTLIER_K * 1.4826 * float(np.median(np.abs(r[keep]))))
        nk = np.abs(r) <= thr
        if (nk == keep).all() or nk.sum() < 6:
            break
        keep = nk
    out = deck.copy()
    out[jj[~keep], ii[~keep]] = False
    return out


def deck_cells(col, row, z, mask: np.ndarray, ground=None):
    """Deck surface of one pier on a local raster. col/row: local cell of every candidate return (already in the z
    window); mask: cells of the pier that may hold deck (pier polygon minus buildings); ground: True for returns the
    provider classified as ground (class 2). A cell with ground returns takes their median (the provider's
    classification wins); other cells are decided by the opening. -> (value raster, deck bool raster, filled bool)."""
    ny, nx = mask.shape
    ground = np.zeros(len(z), bool) if ground is None else np.asarray(ground, bool)
    ok = (col >= 0) & (row >= 0) & (col < nx) & (row < ny)
    col, row, z, ground = col[ok], row[ok], z[ok], ground[ok]
    inm = mask[row, col]
    col, row, z, ground = col[inm], row[inm], z[inm], ground[inm]
    zmin = np.full(mask.shape, np.inf)
    np.minimum.at(zmin, (row, col), z)
    zmin[~np.isfinite(zmin)] = np.nan
    op = opening(zmin)
    deck = mask & np.isfinite(zmin) & np.isfinite(op) & (zmin <= op + DECK_TOL_M)
    keep = deck[row, col] & (z <= op[row, col] + DECK_TOL_M)
    val = _cell_median(row[keep], col[keep], z[keep], nx, mask.shape)
    gv = _cell_median(row[ground], col[ground], z[ground], nx, mask.shape)
    g = np.isfinite(gv)
    val[g], deck = gv[g], deck | g
    deck = _drop_plane_outliers(val, deck) | g          # provider ground cells are never dropped
    filled = np.zeros(mask.shape, bool)
    r = FILL_R_CELLS
    dj, di = np.mgrid[-r:r + 1, -r:r + 1]
    disk = (dj ** 2 + di ** 2) <= r * r
    for j, i in zip(*np.nonzero(mask & ~deck)):
        j0, j1, i0, i1 = max(j - r, 0), min(j + r + 1, ny), max(i - r, 0), min(i + r + 1, nx)
        sub = val[j0:j1, i0:i1][disk[j0 - j + r:j1 - j + r, i0 - i + r:i1 - i + r] & deck[j0:j1, i0:i1]]
        if len(sub) >= FILL_MIN:
            filled[j, i] = True
    fv = val.copy()
    for j, i in zip(*np.nonzero(filled)):
        j0, j1, i0, i1 = max(j - r, 0), min(j + r + 1, ny), max(i - r, 0), min(i + r + 1, nx)
        sub = val[j0:j1, i0:i1][disk[j0 - j + r:j1 - j + r, i0 - i + r:i1 - i + r] & deck[j0:j1, i0:i1]]
        fv[j, i] = np.median(sub)
    return fv, deck, filled


def measure_pier(key, geom, tags, rule, pts, grid, bld, wl, bridges=None):
    """-> pier record (cells only when accepted). pts = (x, y, z, cls) of the box; grid = (x0, y1, res, cols, rows)."""
    import shapely
    x0, y1, res, cols, rows = grid
    rec = {"key": key, "rule": rule, "floating": tags.get("floating") == "yes"}
    if geom is None:
        return dict(rec, accepted=False, reason=rule)
    rec["area_m2"] = int(round(geom.area))
    bx0, by0, bx1, by1 = geom.bounds
    c0 = max(int(np.floor((bx0 - x0) / res)), 0)
    c1 = min(int(np.ceil((bx1 - x0) / res)), cols)
    r0 = max(int(np.floor((y1 - by1) / res)), 0)
    r1 = min(int(np.ceil((y1 - by0) / res)), rows)
    if c1 <= c0 or r1 <= r0:
        return dict(rec, accepted=False, reason="outside_grid")
    xs = x0 + (np.arange(c0, c1) + 0.5) * res
    ys = y1 - (np.arange(r0, r1) + 0.5) * res
    X, Y = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(geom, X, Y)
    inb = shapely.contains_xy(bld, X, Y) if bld is not None and not bld.is_empty else np.zeros(X.shape, bool)
    inbr = shapely.contains_xy(bridges, X, Y) if bridges is not None and not bridges.is_empty else np.zeros(X.shape, bool)
    mask = inside & ~inb & ~inbr
    rec["cells_free"] = int(mask.sum())
    if inbr.any():
        rec["bridge_cells_skipped"] = int((inside & inbr).sum())
    x, y, z, c = pts
    s = (x >= x0 + c0 * res) & (x < x0 + c1 * res) & (y <= y1 - r0 * res) & (y > y1 - r1 * res) \
        & np.isin(c, DECK_CLASSES) & (z > wl + DECK_CLEAR_M) & (z <= wl + DECK_MAX_ABOVE_M)
    col = np.floor((x[s] - x0) / res).astype(np.int64) - c0
    row = np.floor((y1 - y[s]) / res).astype(np.int64) - r0
    val, deck, filled = deck_cells(col, row, z[s], mask, c[s] == 2)
    nd, nf = int(deck.sum()), int(filled.sum())
    cover = (nd + nf) / max(int(mask.sum()), 1)
    rec.update(returns=int(s.sum()), deck_cells=nd, filled_cells=nf, cover_permille=int(round(cover * 1000)))
    if nd:
        dz = val[deck]
        rec["deck_z_mm"] = {k: int(round(float(np.percentile(dz, q)) * 1000)) for k, q in (("p10", 10), ("p50", 50),
                                                                                            ("p90", 90))}
    if nd < MIN_DECK_CELLS:
        return dict(rec, accepted=False, reason="too_few_deck_cells")
    if cover < MIN_COVER:
        return dict(rec, accepted=False, reason="coverage_below_min")
    flag = np.where(deck, 0, np.where(filled, 1, 2))
    rest = inside & ~inb & ~deck & ~filled          # still unmeasured (sparse returns, bridge cells): the pier's median
    val = np.where(rest, float(np.median(val[deck])), val)
    rec["median_filled_cells"] = int(rest.sum())
    jj, ii = np.nonzero(deck | filled | rest)
    rec["cells"] = [[int(i + c0), int(j + r0), int(round(float(val[j, i]) * 1000)), int(flag[j, i])]
                    for j, i in sorted(zip(jj.tolist(), ii.tolist()))]
    return dict(rec, accepted=True)


def measure_band(water, piers, pts, grid):
    import shapely
    from ..shore_surface import band_mask
    x0, y1, res, cols, rows = grid
    xs = x0 + (np.arange(cols) + 0.5) * res
    ys = y1 - (np.arange(rows) + 0.5) * res
    X, Y = np.meshgrid(xs, ys)
    shapely.prepare(water)
    inw = shapely.contains_xy(water, X, Y)
    band = band_mask(water, inw, X, Y, BAND_MAX_M)
    if piers is not None and not piers.is_empty:
        band &= ~shapely.contains_xy(piers, X, Y)
    x, y, z, c = pts
    s = np.isin(c, BAND_CLASSES) & (x >= x0) & (x < x0 + cols * res) & (y <= y1) & (y > y1 - rows * res)
    col = np.floor((x[s] - x0) / res).astype(np.int64)
    row = np.floor((y1 - y[s]) / res).astype(np.int64)
    zz = z[s]
    m = band[row, col]
    k, zz = row[m] * cols + col[m], zz[m]
    o = np.lexsort((zz, k))
    k, zz = k[o], zz[o]
    u, st, n = np.unique(k, return_index=True, return_counts=True)
    cells = [[int(kk % cols), int(kk // cols), int(round(float(np.median(zz[a:a + b])) * 1000)), int(b)]
             for kk, a, b in zip(u.tolist(), st.tolist(), n.tolist())]
    return {"band_max_mm": int(round(BAND_MAX_M * 1000)), "band_cells": int(band.sum()), "cells": cells}


def read_points(las_path: Path, subset: str):
    import laspy
    las = laspy.read(str(las_path))
    h = las.header
    c = np.asarray(las.classification)
    x = np.asarray(las.X, np.int64) * h.scales[0] + h.offsets[0]
    y = np.asarray(las.Y, np.int64) * h.scales[1] + h.offsets[1]
    z = np.asarray(las.Z, np.int64) * h.scales[2] + h.offsets[2]
    if subset in ("even", "odd"):
        s = slice(0 if subset == "even" else 1, None, 2)
        x, y, z, c = x[s], y[s], z[s], c[s]
    return x, y, z, c


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def params_record() -> dict:
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in sorted(globals().items())
            if k.isupper() and isinstance(v, (int, float, tuple)) and k != "MEASURE_VERSION"}


def measure(region: dict, data_root: Path, pts, osm_path: Path):
    """-> the shore_obs document body (without input digests)."""
    import shapely
    from ..shore_surface import grid_record, osm_bridges, osm_piers, water_geometry
    from ..sources import load_dtm
    from ..sources_no import load_osm, sea_polygon
    bbox = tuple(v / 1000.0 for v in region["bbox_mm"])
    epsg = int(region["crs_epsg"])
    dspec = region["inputs"]["dtm"]
    dtm = load_dtm(SimpleNamespace(path=Path(data_root) / dspec["path"], name="dtm"), bbox,
                   int(dspec["declaration"].get("file_crs_epsg", epsg)))
    gr = grid_record(dtm)
    grid = (dtm.x0, dtm.y1, dtm.res, gr["cols"], gr["rows"])
    osm, _ = load_osm(SimpleNamespace(path=osm_path, name="osm"), bbox, epsg)
    sea, _ = sea_polygon(osm["coastline"], bbox)
    bld = shapely.union_all([b.geom for b in osm["building"]]) if osm["building"] else None
    wl = region["params"]["sea_level_mm"] / 1000.0
    br = osm_bridges(osm_path, epsg, BRIDGE_CLEAR_M)
    piers = [measure_pier(k, g, tg, rule, pts, grid, bld, wl, br) for k, g, tg, rule in osm_piers(osm_path, bbox, epsg)]
    geoms = {k: g for k, g, _, _ in osm_piers(osm_path, bbox, epsg)}
    acc = [geoms[p["key"]] for p in piers if p["accepted"]]
    pu = shapely.union_all(acc) if acc else shapely.Polygon()
    water = water_geometry(sea, [w.geom for w in osm["water"]], pu)
    band = measure_band(water, pu, pts, grid)
    return {"schema": "o3e.shore_obs", "schema_version": 1, "producer": MEASURE_VERSION, "region": region["name"],
            "grid": gr, "water_level_mm": region["params"]["sea_level_mm"],
            "params": params_record(),
            "source": "ASPRS class 1 and 2 returns (deck) and class 2 returns (quay band) of the declared lidar tile; "
                      "OSM man_made=pier polygons, buildings, coastline and water as cell selectors only",
            "meaning": "piers: per OSM pier, cells [col, row, z_mm, flag] on the grid (flag 0 deck, 1 median of deck "
                       "cells within FILL_R_CELLS, 2 median of the pier's deck cells), only when accepted; band: land cells within band_max_mm of the "
                       "water [col, row, median z_mm, returns]. Heights in the region vertical datum.",
            "piers": piers, "band": band}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--region", required=True)
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--laz", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--las", default=None, help="an already extracted box LAS of the same tile (classes 1-2)")
    ap.add_argument("--subset", default="all", choices=("all", "even", "odd"))
    a = ap.parse_args(argv)
    from ... import canon
    from .. import pointcloud as PC
    region = json.loads(Path(a.region).read_bytes())
    bbox = tuple(v / 1000.0 for v in region["bbox_mm"])
    laz_p = Path(a.laz)
    osm_p = Path(a.data_root) / region["inputs"]["osm"]["path"]
    laz_sha = _sha(laz_p)
    if laz_sha != region["source_declarations"]["laz"]["sha256"]:
        sys.exit("laz sha256 differs from the region's source declaration")
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    if a.las:
        las_p = Path(a.las)
    else:
        work = Path(a.workdir) if a.workdir else out.parent / (out.name + ".work")
        las_p = work / "box12.las"
        b_mm = region["bbox_mm"]
        PC.run_pdal(PC.extract_pipeline(laz_p, las_p, list(bbox), (1, 2), offset_mm=(b_mm[0], b_mm[1])), work)
    pts = read_points(las_p, a.subset)
    doc = measure(region, Path(a.data_root), pts, osm_p)
    doc.update(subset=a.subset, inputs={"laz_sha256": laz_sha, "osm_sha256": _sha(osm_p)}, returns=int(len(pts[0])))
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    (out / "shore_obs.json").write_bytes(payload)
    side = {"licence_id": "LicenseRef-USGS-3DEP-Terms",
            "attribution": "U.S. Geological Survey, 3D Elevation Program (3DEP); modified by open3dearth (see note)",
            "inputs": {"laz": {"path": str(laz_p), "sha256": laz_sha}},
            "axes": {"osm": {"path": str(osm_p), "sha256": _sha(osm_p)}},
            "note": "derived observation document: pier deck surfaces and quay-band ground heights from lidar returns "
                    "(shore_measure.py); OSM geometry selects cells only", "file": "shore_obs.json",
            "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload), "producer": MEASURE_VERSION,
            "task": "PIER-1", "subset": a.subset, "code_digest": canon.digest_bytes(Path(__file__).read_bytes())}
    (out / "shore_obs.json.provenance.json").write_bytes(json.dumps(side, sort_keys=True, indent=1).encode())
    print(json.dumps({"piers": len(doc["piers"]), "accepted": [p["key"] for p in doc["piers"] if p["accepted"]],
                      "band_cells": len(doc["band"]["cells"]), "sha256": side["sha256"]}))


if __name__ == "__main__":
    main()
