"""KERB-1 offline measurement: curb position, curb height and carriageway width from lidar ground returns, by cross
profiles of each OSM car way (DESIGN_KERB1.md section 2). The compiler never reads the point cloud; it reads the
document this tool writes (kerb_obs.json, sha256 sidecar, pinned in the region).

Method (per OSM car way, per station every STATION_M along the centreline):
  * pool the ASPRS class-2 (ground) returns within +-HALF_LEN_M along the way and +-S_MAX_M across it;
  * remove the along-way grade with a line fit to the returns within CENTRE_M of the centreline;
  * per side, scan a candidate edge e across the profile; fit one line to the returns in [e - W_IN, e) (carriageway)
    and one to [e, e + W_OUT) (walk); the step is h = outer intercept - inner intercept at e; the score is the drop in
    squared error against ONE line over both windows; the best e is the highest score with h in [H_MIN, H_MAX];
  * accept a side only if both windows hold at least MIN_PTS returns, the residual sigma is at most SIGMA_MAX, the step
    is at least T_MIN standard errors, and both window slopes are at most SLOPE_MAX (a quay, wall or ramp is not a curb).
  * e is the middle of the empty gap between the last inner and the first outer return; half the gap is its
    resolution. The per-way value is the median over accepted stations; its spread (MAD) is the reported uncertainty.
Per way, the document also carries intensity medians (carriageway / walk returns) for the surface question.

Usage (repository root, python -I):
  <venv python> -I -B -c "import sys; sys.path.insert(0, '.'); from compiler.real.places.kerb_measure import main; main()"
     --region <region.json> --laz <tile.laz> --osm <overpass.json> --out <dir> [--workdir <tmp>] [--las <box.las>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

MEASURE_VERSION = "kerb-measure@1"
STATION_M = 5.0
HALF_LEN_M = 6.0
S_MAX_M = 14.0
CENTRE_M = 1.5
E_RANGE_M = (1.5, 12.0)
E_STEP_M = 0.05
W_IN_M = 1.5
W_OUT_M = 1.2
GAP_M = 0.3
H_MIN_M, H_MAX_M = 0.05, 0.35
MIN_PTS = 10
SIGMA_MAX_M = 0.05
T_MIN = 8.0
SLOPE_MAX = 0.12
MIN_WAY_STATIONS = 3
CELL_M = 4.0
CAR = ("motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link",
       "secondary_link", "tertiary_link", "unclassified", "residential", "service", "living_street")


class GroundIndex:
    """Class-2 returns hashed on a CELL_M grid (no scipy in the environment)."""

    def __init__(self, x, y, z, inten):
        self.x, self.y, self.z, self.i = x, y, z, inten
        self.x0, self.y0 = float(x.min()), float(y.min())
        cx = np.floor((x - self.x0) / CELL_M).astype(np.int64)
        cy = np.floor((y - self.y0) / CELL_M).astype(np.int64)
        self.nx = int(cx.max()) + 1
        key = cy * self.nx + cx
        self.order = np.argsort(key, kind="stable")
        self.keys = key[self.order]

    def window(self, x0, y0, x1, y1):
        i0, i1 = int(np.floor((x0 - self.x0) / CELL_M)), int(np.floor((x1 - self.x0) / CELL_M))
        j0, j1 = int(np.floor((y0 - self.y0) / CELL_M)), int(np.floor((y1 - self.y0) / CELL_M))
        i0, i1 = max(i0, 0), min(i1, self.nx - 1)
        out = []
        for j in range(max(j0, 0), j1 + 1):
            a = np.searchsorted(self.keys, j * self.nx + i0)
            b = np.searchsorted(self.keys, j * self.nx + i1, side="right")
            out.append(self.order[a:b])
        return np.concatenate(out) if out else np.zeros(0, np.int64)


def edge_scan(sp: np.ndarray, zr: np.ndarray) -> dict | None:
    """One side profile: sp = distance from the centreline (>= 0, m), zr = detrended height (m). -> the accepted curb
    {e, h, res, sigma, t, n_in, n_out, b_in, b_out} or None (never a guess)."""
    o = np.argsort(sp, kind="stable")
    s, z = sp[o], zr[o]
    if len(s) < 2 * MIN_PTS:
        return None
    es = np.arange(E_RANGE_M[0], E_RANGE_M[1] + 1e-9, E_STEP_M)
    # the curb face is smeared over a few decimetres in the returns (horizontal accuracy, ground filter): both fits
    # skip a transition band of +-GAP_M around e, and h is the difference of the two lines extrapolated to e
    lo = np.searchsorted(s, es - GAP_M - W_IN_M)
    m0 = np.searchsorted(s, es - GAP_M)
    m1 = np.searchsorted(s, es + GAP_M)
    hi = np.searchsorted(s, es + GAP_M + W_OUT_M)
    c0 = np.concatenate([[0.0], np.cumsum(np.ones_like(s))])
    c1 = np.concatenate([[0.0], np.cumsum(s)])
    c2 = np.concatenate([[0.0], np.cumsum(s * s)])
    cz = np.concatenate([[0.0], np.cumsum(z)])
    csz = np.concatenate([[0.0], np.cumsum(s * z)])
    czz = np.concatenate([[0.0], np.cumsum(z * z)])

    def sums(a, b, e):
        """Sums over sorted index range [a, b) in coordinates x = s - e (shifted analytically)."""
        n = c0[b] - c0[a]
        sx = (c1[b] - c1[a]) - n * e
        sxx = (c2[b] - c2[a]) - 2 * e * (c1[b] - c1[a]) + n * e * e
        sz = cz[b] - cz[a]
        sxz = (csz[b] - csz[a]) - e * sz
        szz = czz[b] - czz[a]
        return np.stack([n, sx, sxx, sz, sxz, szz])

    Si, So = sums(lo, m0, es), sums(m1, hi, es)
    n_in, a_in, b_in, e_in, ok_in = _fit(Si)
    n_out, a_out, b_out, e_out, ok_out = _fit(So)
    _, _, _, e_j, _ = _fit(Si + So)
    h = a_out - a_in
    sse = e_in + e_out
    score = e_j - sse
    dof = np.maximum(n_in + n_out - 4, 1)
    sigma = np.sqrt(sse / dof)
    se = sigma * np.sqrt(1.0 / np.maximum(n_in, 1) + 1.0 / np.maximum(n_out, 1))
    t = h / np.maximum(se, 1e-6)
    valid = ok_in & ok_out & (n_in >= MIN_PTS) & (n_out >= MIN_PTS) & (h >= H_MIN_M) & (h <= H_MAX_M)
    if not valid.any():
        return None
    i = int(np.argmax(np.where(valid, score, -np.inf)))
    acc = (sigma[i] <= SIGMA_MAX_M) & (t[i] >= T_MIN) & (abs(b_in[i]) <= SLOPE_MAX) & (abs(b_out[i]) <= SLOPE_MAX)
    if not acc:
        return None
    near = valid & (score >= 0.9 * score[i])          # e resolution: span of candidates within 10 % of the best score
    return {"e": float(es[i]), "res": float(max(es[near].max() - es[i], es[i] - es[near].min(), E_STEP_M)),
            "h": float(h[i]), "sigma": float(sigma[i]), "t": float(t[i]), "n_in": int(n_in[i]),
            "n_out": int(n_out[i]), "b_in": float(b_in[i]), "b_out": float(b_out[i])}


def _fit(S):
    """Least-squares line z = a + b x from stacked sums (n, sx, sxx, sz, sxz, szz) -> (n, a, b, sse, ok)."""
    n, sx, sxx, sz, sxz, szz = S
    den = n * sxx - sx * sx
    ok = (n >= 2) & (den > 1e-12)
    den = np.where(ok, den, 1.0)
    b = np.where(ok, (n * sxz - sx * sz) / den, 0.0)
    a = np.where(n > 0, (sz - b * sx) / np.maximum(n, 1), 0.0)
    sse = szz - 2 * a * sz - 2 * b * sxz + n * a * a + 2 * a * b * sx + b * b * sxx
    return n, a, b, np.maximum(sse, 0.0), ok


def station_frames(line, step=STATION_M):
    """Stations every `step` m (first at step/2) with unit tangent and left normal (from +-2 m chords)."""
    L = line.length
    if L < STATION_M:
        return []
    ds = np.arange(step / 2.0, L, step)
    out = []
    for d in ds:
        p = line.interpolate(d)
        a, b = line.interpolate(max(d - 2.0, 0.0)), line.interpolate(min(d + 2.0, L))
        t = np.array([b.x - a.x, b.y - a.y])
        nt = np.hypot(*t)
        if nt < 1e-6:
            continue
        t /= nt
        out.append((float(d), np.array([p.x, p.y]), t, np.array([-t[1], t[0]])))
    return out


def measure_station(G: GroundIndex, p, t, n):
    r = np.hypot(HALF_LEN_M, S_MAX_M)
    idx = G.window(p[0] - r, p[1] - r, p[0] + r, p[1] + r)
    if not len(idx):
        return None
    dx, dy = G.x[idx] - p[0], G.y[idx] - p[1]
    u = dx * t[0] + dy * t[1]
    s = dx * n[0] + dy * n[1]
    m = (np.abs(u) <= HALF_LEN_M) & (np.abs(s) <= S_MAX_M)
    idx, u, s = idx[m], u[m], s[m]
    z = G.z[idx]
    c = np.abs(s) <= CENTRE_M
    if c.sum() < MIN_PTS:
        return {"centre_pts": int(c.sum())}
    A = np.column_stack([np.ones(c.sum()), u[c]])
    coef, *_ = np.linalg.lstsq(A, z[c], rcond=None)
    zr = z - (coef[0] + coef[1] * u)
    res = {"centre_pts": int(c.sum()), "grade": float(coef[1]), "z_centre": float(coef[0])}
    for side, sg in (("left", 1.0), ("right", -1.0)):
        sp = sg * s
        k = sp >= 0.3
        res[side] = edge_scan(sp[k], zr[k])
        if res[side] is not None:
            e = res[side]["e"]
            ii = G.i[idx[k]]
            spk = sp[k]
            road = (spk < e - 0.5) & (spk > 0.3)
            walk = (spk > e + 0.3) & (spk < e + W_OUT_M)
            res[side]["int_road"] = float(np.median(ii[road])) if road.sum() >= 5 else None
            res[side]["int_walk"] = float(np.median(ii[walk])) if walk.sum() >= 5 else None
    return res


def _mad(a):
    a = np.asarray(a, np.float64)
    return float(np.median(np.abs(a - np.median(a)))) if len(a) else None


def measure_way(G, key, lines, tags):
    """All parts of one OSM way (clipped to the box) -> one record; stations carry their part index."""
    rows = []
    for k, line in enumerate(lines):
        for d, p, t, n in station_frames(line):
            r = measure_station(G, p, t, n)
            rows.append({"part": k, "d": round(d, 3), "xy": [round(float(p[0]), 3), round(float(p[1]), 3)],
                         "t": [round(float(t[0]), 6), round(float(t[1]), 6)], **(_round(r) if r else {})})
    L = [r["left"]["e"] for r in rows if r.get("left")]
    R = [r["right"]["e"] for r in rows if r.get("right")]
    both = [r for r in rows if r.get("left") and r.get("right")]
    W = [r["left"]["e"] + r["right"]["e"] for r in both]
    H = [r[s]["h"] for r in rows for s in ("left", "right") if r.get(s)]
    way = {"key": key, "highway": tags.get("highway", ""), "service": tags.get("service", ""),
           "length_m": round(sum(g.length for g in lines), 3), "stations": len(rows), "left_ok": len(L), "right_ok": len(R),
           "both_ok": len(both), "rows": rows}
    if len(L) >= MIN_WAY_STATIONS and len(R) >= MIN_WAY_STATIONS:
        way["measured"] = {
            "left_m": round(float(np.median(L)), 3), "right_m": round(float(np.median(R)), 3),
            "left_mad_m": round(_mad(L), 3), "right_mad_m": round(_mad(R), 3),
            "width_m": round(float(np.median(L) + np.median(R)), 3),
            "width_mad_m": round(_mad(W), 3) if len(W) >= MIN_WAY_STATIONS else None,
            "h_median_m": round(float(np.median(H)), 3), "h_mad_m": round(_mad(H), 3), "h_n": len(H)}
    return way


def _round(r):
    out = {}
    for k, v in r.items():
        if isinstance(v, dict):
            out[k] = {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()}
        elif isinstance(v, float):
            out[k] = round(v, 4)
        else:
            out[k] = v
    return out


def car_ways(osm_path: Path, epsg: int, bbox):
    """OSM car ways as region-CRS LineStrings, clipped to the box (the same reader the compiler uses)."""
    import shapely
    from ..sources_no import LonLatToRegion
    doc = json.loads(osm_path.read_bytes())
    conv = LonLatToRegion(epsg)
    box = shapely.box(*bbox)
    out = {}
    for e in doc["elements"]:
        tg = e.get("tags") or {}
        if e["type"] != "way" or tg.get("highway") not in CAR or len(e.get("geometry") or []) < 2:
            continue
        if any(tg.get(k, "no") not in ("no", "") for k in ("bridge", "tunnel", "covered")) or tg.get("area") == "yes":
            continue
        g = shapely.intersection(shapely.linestrings(conv(e["geometry"])), box)
        for part in shapely.get_parts(g) if not g.is_empty else []:   # no line_merge: keep the way direction
            if part.geom_type == "LineString" and part.length >= 2 * STATION_M:
                out.setdefault(f"way/{e['id']}", ([], {k: str(v) for k, v in tg.items()}))[0].append(part)
    return [(k, sorted(v[0], key=lambda g: tuple(g.coords[0])), v[1]) for k, v in sorted(out.items())]


def read_ground(las_path: Path):
    import laspy
    las = laspy.read(str(las_path))
    h = las.header
    c = np.asarray(las.classification)
    m = c == 2
    x = np.asarray(las.X, np.int64)[m] * h.scales[0] + h.offsets[0]
    y = np.asarray(las.Y, np.int64)[m] * h.scales[1] + h.offsets[1]
    z = np.asarray(las.Z, np.int64)[m] * h.scales[2] + h.offsets[2]
    return x, y, z, np.asarray(las.intensity, np.float64)[m]


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def params_record() -> dict:
    return {k: v for k, v in globals().items() if k.isupper() and isinstance(v, (int, float)) or k in ("E_RANGE_M",)}


def build_doc(region, ways_meas, laz_sha, osm_sha, n_ground):
    return {"schema": "o3e.kerb_obs", "schema_version": 1, "producer": MEASURE_VERSION, "region": region["name"],
            "source": "ASPRS class-2 (ground) returns of the declared lidar tile; OSM car way centrelines as profile "
                      "axes only",
            "inputs": {"laz_sha256": laz_sha, "osm_sha256": osm_sha}, "ground_points": n_ground,
            "params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in sorted(params_record().items())},
            "meaning": "per way: stations with accepted curb edges (e = distance from the OSM centreline, m; h = curb "
                       "step, m; res = half the empty gap at the edge, m); 'measured' = per-way medians when at least "
                       "MIN_WAY_STATIONS stations are accepted on each side. Detection is a rule on observed returns.",
            "ways": ways_meas}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--region", required=True)
    ap.add_argument("--laz", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--las", default=None, help="an already extracted box LAS of the same tile (classes 1-2)")
    a = ap.parse_args(argv)
    from ... import canon
    from .. import pointcloud as PC
    region = json.loads(Path(a.region).read_bytes())
    bbox = tuple(v / 1000.0 for v in region["bbox_mm"])
    laz_p, osm_p = Path(a.laz), Path(a.osm)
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
    x, y, z, it = read_ground(las_p)
    inb = (x >= bbox[0]) & (x < bbox[2]) & (y >= bbox[1]) & (y < bbox[3])
    G = GroundIndex(x[inb], y[inb], z[inb], it[inb])
    ways = [measure_way(G, k, g, tg) for k, g, tg in car_ways(osm_p, region["crs_epsg"], bbox)]
    doc = build_doc(region, ways, laz_sha, _sha(osm_p), int(inb.sum()))
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()   # floats: rounded, repr-stable
    (out / "kerb_obs.json").write_bytes(payload)
    side = {"licence_id": "LicenseRef-USGS-3DEP-Terms",
            "attribution": "U.S. Geological Survey, 3D Elevation Program (3DEP); modified by open3dearth (see note)",
            "inputs": {"laz": {"path": str(laz_p), "sha256": laz_sha}},       # the measured source (crs_evidence)
            "axes": {"osm": {"path": str(osm_p), "sha256": _sha(osm_p)}},     # profile axes only, not measured data
            "note": "derived observation document: curb edges and heights detected in lidar ground returns across OSM "
                    "car way centrelines (kerb_measure.py)", "file": "kerb_obs.json",
            "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload), "producer": MEASURE_VERSION,
            "task": "KERB-1", "code_digest": canon.digest_bytes(Path(__file__).read_bytes())}
    (out / "kerb_obs.json.provenance.json").write_bytes(json.dumps(side, sort_keys=True, indent=1).encode())
    n_meas = sum(1 for w in ways if "measured" in w)
    print(json.dumps({"ways": len(ways), "measured_ways": n_meas, "sha256": side["sha256"]}))


if __name__ == "__main__":
    main()
