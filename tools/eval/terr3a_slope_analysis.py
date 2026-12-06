"""TERR-3a: decomposition of the validator's `connectivity.drivable_slope` result for a release (diagnosis only).

Run:  nice -n 19 $PY -I -B tools/eval/terr3a_slope_analysis.py --region ber --release <release dir> --out <scratch dir>
Deterministic; single thread; no compile; changes nothing in the release or in the compiler.

Stage A (release files only, through compiler.validate.artifacts.load_scene, the validator's own reader):
  reproduces the validator metric exactly, then decomposes it (class / road type / z rule / grade+angle histograms,
  longitudinal vs lateral components, micro vs macro slope, triangle conditioning, structure adjacency, clusters).
Stage B (Bergen only, optional, --source): cross-checks road features against the digest-bound raw inputs the release
  was built from (NVDB centreline Z, Hoydedata 1 m DTM). Inputs are verified against manifest.inputs digests
  (compiler.validate.sources.bind_inputs); on mismatch stage B is skipped.

Definitions (identical to compiler/validate/connectivity.py, DRIVABLE = road, tunnel_road, bridge_structure):
  triangle plane z = a x + b y + c ; grade g = |grad z| = hypot(a, b) = tan(theta) ; angle theta = atan(g)
  population: up-facing (normal z > 0), non-vertical (|n_z|/|n| >= sin 1 deg) triangles of DRIVABLE features
  weight: plan (x,y) projected area; limit drivable_grade_max = 0.15 (theta = 8.53 deg); S1 reference 45 deg (g = 1)
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from compiler.validate import artifacts as A                      # noqa: E402
from compiler.validate.geometry import area_xy                    # noqa: E402
from compiler.validate.policy import DEFAULT_POLICY as POL, DRIVABLE   # noqa: E402

LIMIT = POL.drivable_grade_max
STRUCT_CLASSES = ("tunnel_portal", "tunnel_bore", "bridge_structure", "bridge_abutment", "bank_wall", "bridge_pier")
STRUCT_NEAR_M = 6.0
CELL_MACRO_M = 6.0           # macro slope: area-weighted mean gradient per (feature, 6 m cell)
CLUSTER_CELL_M = 15.0
POOR_ASPECT = 20.0
POOR_AREA3_M2 = 0.005
WIN_M = 20.0                 # window for source / mesh longitudinal grades
STEP_M = 2.0


def deg(g):
    return np.degrees(np.arctan(g))


def md(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def f(x, n=1):
    return f"{x:.{n}f}" if x == x else "nan"


def wq(v, w, q):
    if not len(v):
        return float("nan")
    o = np.argsort(v, kind="stable")
    c = np.cumsum(w[o])
    return float(v[o][min(np.searchsorted(c, q * c[-1]), len(v) - 1)])


# ---------------------------------------------------------------------------------------------------- stage A
def stage_a(sc, region):
    R = {}
    up = sc.up_mask(POL)
    isdf = np.isin(sc.cls, list(DRIVABLE))
    isd = isdf[sc.S]
    t = np.flatnonzero(up & isd)
    a, b, _ = sc.planes()
    ga, gb = a[t], b[t]
    g = np.hypot(ga, gb)
    ar = area_xy(sc, t)
    S = sc.S[t]
    nf = len(sc.fids)
    P = sc.P[t]
    e = [np.linalg.norm(P[:, (i + 1) % 3] - P[:, i], axis=1) for i in range(3)]
    A3 = sc.area[t]
    emax = np.maximum(np.maximum(e[0], e[1]), e[2])
    emin = np.minimum(np.minimum(e[0], e[1]), e[2])
    with np.errstate(divide="ignore", invalid="ignore"):
        aspect = emax ** 2 / (2 * A3)
        sinmin = 2 * A3 / (emax * np.maximum(emin, 1e-12))      # sin of the angle between the longest and shortest edge (approx min angle)
    minang = np.degrees(np.arcsin(np.clip(sinmin, 0, 1)))
    over = g > LIMIT
    steep = g > 1.0
    R["validator_reproduction"] = {
        "triangles_drivable_all": int(isd.sum()), "excluded_vertical": int((isd & sc.vertical_mask(POL)).sum()),
        "excluded_down_facing": int((isd & sc.down_mask(POL)).sum()), "population_up_nonvertical": int(len(t)),
        "drivable_area_m2": float(ar.sum()), "area_over_limit_m2": float(ar[over].sum()),
        "share_over_limit_by_plan_area": float(ar[over].sum() / ar.sum()),
        "share_over_limit_by_3d_area": float(A3[over].sum() / A3.sum()),
        "share_over_limit_by_triangle_count": float(over.mean()),
        "area_over_45deg_m2": float(ar[steep].sum()), "share_over_45deg_by_plan_area": float(ar[steep].sum() / ar.sum()),
        "share_over_45deg_by_3d_area": float(A3[steep].sum() / A3.sum()),
        "share_over_45deg_by_triangle_count": float(steep.mean()),
        "share_over_45deg_of_over_limit_area": float(ar[steep].sum() / max(ar[over].sum(), 1e-12)),
        "max_grade": float(g.max()), "max_angle_deg": float(deg(g.max())),
        "p99_grade_area_weighted": wq(g, ar, 0.99), "p50_grade_area_weighted": wq(g, ar, 0.5),
        "features_over_limit": int(len(np.unique(S[over]))),
    }
    # ---- tables
    tabs = {}
    gb_edges = [0, 0.05, 0.10, 0.15, 0.25, 0.5, 1, 2, 5, 1e9]
    rows = []
    for lo, hi in zip(gb_edges[:-1], gb_edges[1:]):
        m = (g >= lo) & (g < hi)
        rows.append((f"{lo:g} - {hi:g}" if hi < 1e8 else f">= {lo:g}", f"{f(deg(lo))} - {f(deg(hi)) if hi < 1e8 else '90'}",
                     m.sum(), f(ar[m].sum(), 0), f(100 * ar[m].sum() / ar.sum()), f(100 * A3[m].sum() / A3.sum()), f(100 * m.mean())))
    tabs["grade_histogram"] = md(rows, ["grade (tan)", "angle (deg, atan)", "triangles", "plan area m2", "% plan area", "% 3D area", "% triangles"])
    # by class
    rows = []
    for c in DRIVABLE:
        m = sc.cls[S] == c
        if m.any():
            rows.append((c, int(m.sum()), f(ar[m].sum(), 0), f(ar[m & over].sum(), 0), f(100 * ar[m & over].sum() / ar[m].sum()),
                         f(ar[m & steep].sum(), 0), f(100 * ar[m & steep].sum() / ar[m].sum(), 2),
                         f(100 * ar[m & over].sum() / ar[over].sum())))
    tabs["by_class"] = md(rows, ["class", "triangles", "area m2", "over 0.15 m2", "% of class", ">45deg m2", "% of class", "% of all over-limit"])

    def attr(i, k):
        return sc.attrs[i].get(k)
    key = {}
    for i in np.flatnonzero(isdf):
        key[i] = (sc.cls[i], attr(i, "src_type_veg") or "-", attr(i, "z_rule") or "-")
    agg = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    tot = np.bincount(S, ar, nf)
    ov = np.bincount(S, ar * over, nf)
    st = np.bincount(S, ar * steep, nf)
    for i, k in key.items():
        r = agg[k]
        r[0] += 1
        r[1] += tot[i]
        r[2] += ov[i]
        r[3] += st[i]
    rows = [(k[0], k[1], k[2], v[0], f(v[1], 0), f(v[2], 0), f(100 * v[2] / v[1]) if v[1] else "-", f(v[3], 0))
            for k, v in sorted(agg.items(), key=lambda kv: -kv[1][2]) if v[1] > 0]
    tabs["by_class_type_zrule"] = md(rows, ["class", "NVDB type_veg", "z_rule", "features", "area m2", "over 0.15 m2", "% of group", ">45deg m2"])
    # ---- per-feature axis, longitudinal / lateral (area-weighted PCA axis of the feature's own vertices)
    order = np.argsort(sc.S, kind="stable")
    starts = np.searchsorted(sc.S[order], np.arange(nf + 1))
    ux = np.zeros(nf)
    uy = np.zeros(nf)
    elong = np.zeros(nf)
    for i in np.flatnonzero(isdf):
        tr = sc.T[order[starts[i]:starts[i + 1]]]
        v = sc.V[np.unique(tr)][:, :2]
        if len(v) < 3:
            continue
        w, vec = np.linalg.eigh(np.cov((v - v.mean(0)).T))
        ux[i], uy[i] = vec[0, 1], vec[1, 1]
        elong[i] = math.sqrt(max(w[1], 1e-12) / max(w[0], 1e-12))
    gl = np.abs(ga * ux[S] + gb * uy[S])
    gt = np.abs(-ga * uy[S] + gb * ux[S])
    # ---- macro slope: mean gradient per (feature, 6 m cell)
    C = sc.P[t].mean(1)
    ci = np.floor(C[:, 0] / CELL_MACRO_M).astype(np.int64)
    cj = np.floor(C[:, 1] / CELL_MACRO_M).astype(np.int64)
    keyc = (S.astype(np.int64) * 4096 + (ci + 2048) % 4096) * 4096 + (cj + 2048) % 4096
    uk, inv = np.unique(keyc, return_inverse=True)
    wsum = np.bincount(inv, ar)
    ma = np.bincount(inv, ar * ga) / wsum
    mb = np.bincount(inv, ar * gb) / wsum
    mga, mgb = ma[inv], mb[inv]
    macro = np.hypot(mga, mgb)
    mlong = np.abs(mga * ux[S] + mgb * uy[S])
    mlat = np.abs(-mga * uy[S] + mgb * ux[S])
    rough = np.hypot(ga - mga, gb - mgb)
    # ---- structure adjacency
    Tc = sc.P.mean(1)[:, :2]
    sm = np.isin(sc.cls[sc.S], STRUCT_CLASSES) & (~sc.vertical_mask(POL))
    sidx = np.flatnonzero(sm)
    if len(sidx):
        Pp = sc.P[sidx][:, :, :2]
        polys = shapely.polygons(np.concatenate([Pp, Pp[:, :1]], axis=1))
        un = shapely.buffer(shapely.union_all(polys), STRUCT_NEAR_M)
        shapely.prepare(un)
        near_struct = shapely.contains_xy(un, C[:, 0], C[:, 1])
    else:
        near_struct = np.zeros(len(t), bool)
    near_by = {}
    for cn in STRUCT_CLASSES:
        sm2 = np.flatnonzero((sc.cls[sc.S] == cn) & (~sc.vertical_mask(POL)))
        if len(sm2):
            Pq = sc.P[sm2][:, :, :2]
            u2 = shapely.buffer(shapely.union_all(shapely.polygons(np.concatenate([Pq, Pq[:, :1]], axis=1))), STRUCT_NEAR_M)
            shapely.prepare(u2)
            near_by[cn] = shapely.contains_xy(u2, C[:, 0], C[:, 1])
    own_struct = np.isin(sc.cls[S], ("bridge_structure", "tunnel_road"))
    poor = (aspect > POOR_ASPECT) | (A3 < POOR_AREA3_M2)
    # ---- exclusive taxonomy of over-limit triangles (priority order, documented in the report)
    tax = np.full(len(t), "", dtype=object)
    reliable = elong[S] >= 2.0
    tax[over] = "X_cross_slope"
    m = over & (macro > LIMIT) & reliable & (mlong > LIMIT)
    tax[m] = "L_steep_longitudinal"
    m = over & (macro > LIMIT) & ~reliable
    tax[m] = "M_steep_axis_undetermined"
    tax[over & (macro <= LIMIT)] = "N_micro_relief_macro_flat"
    tax[over & poor] = "Q_poorly_conditioned"
    tax[over & (near_struct | own_struct)] = "S_structure_adjacent_or_own"
    TAX = ["S_structure_adjacent_or_own", "Q_poorly_conditioned", "N_micro_relief_macro_flat",
           "L_steep_longitudinal", "X_cross_slope", "M_steep_axis_undetermined"]
    rows = []
    for k in TAX:
        mm = tax == k
        rows.append((k, int(mm.sum()), f(ar[mm].sum(), 0), f(100 * ar[mm].sum() / ar[over].sum()), f(100 * ar[mm].sum() / ar.sum(), 2),
                     f(ar[mm & steep].sum(), 0), f(wq(g[mm], ar[mm], .5), 2) if mm.any() else "-"))
    tabs["taxonomy"] = md(rows, ["exclusive category (priority top to bottom)", "triangles", "area m2", "% of over-limit", "% of drivable area", ">45deg m2", "median grade"])
    # longitudinal vs lateral (over-limit, reliable axis only; not exclusive with the taxonomy)
    rel_over = over & reliable
    both = rel_over & (gl > LIMIT) & (gt > LIMIT)
    lo_ = rel_over & (gl > LIMIT) & (gt <= LIMIT)
    la_ = rel_over & (gl <= LIMIT) & (gt > LIMIT)
    rows = [("longitudinal only (|g_l|>0.15, |g_t|<=0.15)", f(ar[lo_].sum(), 0)), ("lateral only", f(ar[la_].sum(), 0)),
            ("both components > 0.15", f(ar[both].sum(), 0)),
            ("axis unreliable (feature elongation < 2)", f(ar[over & ~reliable].sum(), 0))]
    tabs["long_lat"] = md(rows, ["over-limit triangle component (feature PCA axis; per-triangle gradient)", "area m2"])
    qrows = []
    for nm, m in (("g <= 0.15", ~over), ("0.15 < g <= 1", over & ~steep), ("g > 1 (45 deg)", steep), ("over-limit & macro(6 m) <= 0.15", over & (macro <= LIMIT))):
        qrows.append((nm, int(m.sum()), f(np.median(ar[m]), 3), f(np.median(A3[m]), 3), f(np.median(aspect[m]), 1), f(np.percentile(aspect[m], 95), 1),
                      f(100 * poor[m].mean()), f(100 * ar[m & poor].sum() / max(ar[m].sum(), 1e-12)), f(np.median(rough[m]), 2), f(np.median(macro[m]), 3)))
    tabs["quality"] = md(qrows, ["population", "triangles", "median plan area m2", "median 3D area m2", "median aspect", "p95 aspect", "% poor (count)", "% poor (area)", "median roughness |g - g_6m|", "median macro grade"])
    rows = []
    for cn, nm in near_by.items():
        only = nm & ~np.any([v for k, v in near_by.items() if k != cn], axis=0) if len(near_by) > 1 else nm
        rows.append((cn, f(ar[nm].sum(), 0), f(ar[over & nm].sum(), 0), f(100 * ar[over & nm].sum() / ar[nm].sum()), f(ar[steep & nm].sum(), 0),
                     f(ar[over & nm & (sc.cls[S] == "road")].sum(), 0)))
    tabs["near_structure_classes"] = md(rows, [f"within {STRUCT_NEAR_M:g} m (plan) of class", "drivable area m2", "over-limit m2", "% over", ">45deg m2", "over-limit m2 on class=road"])
    rows = []
    wr = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0])
    for i in np.flatnonzero(isdf):
        k = (str(sc.cls[i]), str(attr(i, "width_rule")))
        wr[k][0] += tot[i]; wr[k][1] += ov[i]; wr[k][2] += st[i]; wr[k][3] += 1
    tabs["by_width_rule"] = md([(k[0], k[1], v[3], f(v[0], 0), f(v[1], 0), f(100 * v[1] / v[0]) if v[0] else "-", f(v[2], 0)) for k, v in sorted(wr.items(), key=lambda kv: -kv[1][1]) if v[0] > 0],
                               ["class", "width_rule", "features", "area m2", "over m2", "% over", ">45deg m2"])
    bs = [(sc.fids[i], f(tot[i], 0), f(ov[i], 0), f(wq(g[S == i], ar[S == i], .5), 3), f(g[S == i].max(), 2), str(attr(i, "z_rule")), str(attr(i, "nvdb_name") or "-"))
          for i in np.flatnonzero((sc.cls == "bridge_structure") & (ov > 0))]
    tabs["bridge_structure_over_limit"] = md(sorted(bs, key=lambda r: -float(r[2])), ["feature", "area m2", "over m2", "median grade", "max grade", "z_rule", "name"])
    R["poor_triangle_diagnostic_over_limit_area_if_poor_excluded_m2"] = float(ar[over & ~poor].sum())
    R["poor_definition"] = f"aspect = Lmax^2/(2*A3d) > {POOR_ASPECT} or 3D area < {POOR_AREA3_M2} m2"
    # ---- per-feature table + clusters
    pf = []
    for i in np.flatnonzero(ov > 0):
        mm = S == i
        pf.append(dict(fid=sc.fids[i], cls=str(sc.cls[i]), name=attr(i, "nvdb_name") or attr(i, "src_adresse") or "", type_veg=attr(i, "src_type_veg") or "",
                       area=float(tot[i]), over=float(ov[i]), steep=float(st[i]), gmax=float(g[mm].max()), g50=wq(g[mm], ar[mm], .5),
                       elong=float(elong[i]), width_mm=attr(i, "width_mm"), idx=int(i)))
    pf.sort(key=lambda r: (-r["over"], r["fid"]))
    R["features_over"] = pf
    # clusters: connected components (8-neighbour) of 15 m cells containing over-limit triangles
    oi = np.flatnonzero(over)
    cx = np.floor(C[oi, 0] / CLUSTER_CELL_M).astype(int)
    cy = np.floor(C[oi, 1] / CLUSTER_CELL_M).astype(int)
    cells = {}
    for k, (x, y) in enumerate(zip(cx, cy)):
        cells.setdefault((x, y), []).append(k)
    par = {c: c for c in cells}

    def find(c):
        while par[c] != c:
            par[c] = par[par[c]]
            c = par[c]
        return c
    for (x, y) in sorted(cells):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if n in cells:
                    ra, rb = find((x, y)), find(n)
                    if ra != rb:
                        par[max(ra, rb)] = min(ra, rb)
    comp = collections.defaultdict(list)
    for c, ks in cells.items():
        comp[find(c)].extend(ks)
    cl = []
    for root, ks in comp.items():
        ks = np.array(sorted(ks))
        ti = oi[ks]
        w = ar[ti]
        cl.append(dict(tri=ti, area=float(w.sum())))
    cl.sort(key=lambda c: (-c["area"], int(c["tri"][0])))
    R["n_clusters"] = len(cl)
    R["_cluster_arrays"] = dict(cl=cl)
    R["_arrays"] = dict(t=t, g=g, ar=ar, S=S, tax=tax, gl=gl, gt=gt, macro=macro, mlong=mlong, mlat=mlat, aspect=aspect, poor=poor, C=C,
                        near_struct=near_struct, elong=elong, over=over, steep=steep, ux=ux, uy=uy, rough=rough, A3=A3, minang=minang)
    R["tables"] = tabs
    return R


# ---------------------------------------------------------------------------------------------------- stage B
def stage_b(sc, rel, A_):
    """Bergen only: NVDB centreline Z, DTM, delivered mesh along each road feature's own source centreline."""
    from compiler.validate import sources as SRC
    import rasterio
    man = json.loads((rel / "manifest.json").read_bytes())
    files = SRC.bind_inputs("bergen_slice1", man["inputs"])
    dtm_p = Path(SRC.data_root()) / "raw/hoydedata-dtm/bergen_slice1/dtm_1m.tif"
    dig = {i["name"]: i["digest"] for i in man["inputs"]}
    if SRC.sha256(dtm_p) != dig.get("dtm"):
        raise SRC.SourceUnavailable("dtm digest mismatch")
    to = SRC.ToFrame(man["frame"]["record"], "EPSG:25833")
    with rasterio.open(dtm_p) as ds:
        Z = ds.read(1).astype(np.float64)
        T = ds.transform
        assert abs(T.b) < 1e-12 and abs(T.d) < 1e-12 and T.e < 0
        dtm_meta = dict(transform=tuple(T)[:6], shape=Z.shape)

    def dtm_at(x, y):
        c = (x - T.c) / T.a - 0.5
        r = (y - T.f) / T.e - 0.5
        c0 = np.floor(c).astype(int)
        r0 = np.floor(r).astype(int)
        ok = (c0 >= 0) & (r0 >= 0) & (c0 < Z.shape[1] - 1) & (r0 < Z.shape[0] - 1)
        c0c, r0c = np.clip(c0, 0, Z.shape[1] - 2), np.clip(r0, 0, Z.shape[0] - 2)
        fc, fr = c - c0, r - r0
        z = (Z[r0c, c0c] * (1 - fc) * (1 - fr) + Z[r0c, c0c + 1] * fc * (1 - fr) + Z[r0c + 1, c0c] * (1 - fc) * fr + Z[r0c + 1, c0c + 1] * fc * fr)
        return np.where(ok, z, np.nan)

    doc = json.loads(files["nvdb_vegnett"].read_bytes())
    segs = {o["referanse"]: o for o in doc["objekter"]}
    # tree over the up-facing drivable triangles
    up = sc.up_mask(POL)
    ti_all = np.flatnonzero(up & np.isin(sc.cls[sc.S], list(DRIVABLE)))
    Pp = sc.P[ti_all][:, :, :2]
    tree = shapely.STRtree(shapely.polygons(np.concatenate([Pp, Pp[:, :1]], axis=1)))
    a, b, c = sc.planes()
    own = sc.S[ti_all]

    def mesh_z(fi, xy):
        pi, hit = tree.query(shapely.points(xy), predicate="intersects")
        k = own[hit] == fi
        pi, hit = pi[k], ti_all[hit[k]]
        z = np.full(len(xy), np.nan)
        z[pi] = a[hit] * xy[pi, 0] + b[hit] * xy[pi, 1] + c[hit]
        return z

    def win_grade(s, z):
        """max |dz/ds| over windows of WIN_M (needs both samples valid); also 90th percentile of |window grade|."""
        n = int(round(WIN_M / STEP_M))
        if len(s) <= n:
            return float("nan"), float("nan"), 0
        d = (z[n:] - z[:-n]) / (s[n:] - s[:-n])
        d = d[np.isfinite(d)]
        if not len(d):
            return float("nan"), float("nan"), 0
        return float(np.abs(d).max()), float(np.percentile(np.abs(d), 90)), int(len(d))

    out = {}
    lines_enu = {}
    for i, fid in enumerate(sc.fids):
        if sc.cls[i] != "road":
            continue
        ks = [k for s_, k in sc.ext[i] if s_ == "no.nvdb.vegnett"]
        if not ks or ks[0] not in segs:
            continue
        o = segs[ks[0]]
        xyz = np.array(shapely.get_coordinates(shapely.from_wkt(o["geometri"]["wkt"]), include_z=True))
        sentinel = bool((xyz[:, 2] <= -1000).any()) if len(xyz) else True
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(xyz[:, :2], axis=0).T))]
        if d[-1] < 1.0:
            continue
        n = max(int(d[-1] / STEP_M) + 1, 2)
        s = np.linspace(0, d[-1], n)
        x = np.interp(s, d, xyz[:, 0])
        y = np.interp(s, d, xyz[:, 1])
        zn = np.interp(s, d, xyz[:, 2])
        enu = to.enu(x, y, 0.0)[:, :2]
        # tangent / normal in UTM, offsets in UTM, then to ENU
        tx, ty = np.gradient(x), np.gradient(y)
        tn = np.hypot(tx, ty)
        tx, ty = tx / tn, ty / tn
        w = (sc.attrs[i].get("width_mm") or 6500) / 1000.0
        off = min(2.0, 0.35 * w)
        zl = dtm_at(x - ty * off, y + tx * off)
        zr = dtm_at(x + ty * off, y - tx * off)
        zd = dtm_at(x, y)
        eL = to.enu(x - ty * off, y + tx * off, 0.0)[:, :2]
        eR = to.enu(x + ty * off, y - tx * off, 0.0)[:, :2]
        lines_enu[fid] = enu
        mz = mesh_z(i, enu)
        mzl, mzr = mesh_z(i, eL), mesh_z(i, eR)
        sd = np.r_[0, np.cumsum(np.hypot(*np.diff(enu, axis=0).T))]
        cross_m = (mzl - mzr) / (2 * off)
        cross_d = (zl - zr) / (2 * off)
        nv, nv90, _ = win_grade(s, zn)
        dv, dv90, _ = win_grade(s, zd)
        mv, mv90, nm = win_grade(sd, mz)
        out[fid] = dict(length_m=float(d[-1]), width_m=float(w), n_nvdb_pts=int(len(xyz)), z_sentinel=sentinel,
                        nvdb_z_acc_cm=((o["geometri"].get("kvalitet") or {}).get("nøyaktighetHøyde")),
                        nvdb_win_max=nv, nvdb_win_p90=nv90, dtm_win_max=dv, dtm_win_p90=dv90, mesh_win_max=mv, mesh_win_p90=mv90,
                        mesh_cover=float(np.isfinite(mz).mean()),
                        cross_mesh_p95=float(np.nanpercentile(np.abs(cross_m), 95)) if np.isfinite(cross_m).any() else float("nan"),
                        cross_dtm_p95=float(np.nanpercentile(np.abs(cross_d), 95)) if np.isfinite(cross_d).any() else float("nan"),
                        cross_mesh_med=float(np.nanmedian(cross_m)) if np.isfinite(cross_m).any() else float("nan"),
                        cross_off_m=float(off), type_veg=o.get("typeVeg"), detaljniva=o.get("detaljnivå"),
                        xy_utm=[float(x[len(x) // 2]), float(y[len(y) // 2])],
                        mesh_minus_dtm_med=float(np.nanmedian(mz - zd)) if np.isfinite(mz - zd).any() else float("nan"))
    # affine UTM<->ENU residual check (quality of the plan mapping used here)
    gx, gy = np.meshgrid(np.linspace(-31600, -30700, 7), np.linspace(6733150, 6734050, 7))
    e = to.enu(gx.ravel(), gy.ravel(), 0.0)
    M = np.c_[gx.ravel(), gy.ravel(), np.ones(gx.size)]
    sol, *_ = np.linalg.lstsq(M, e[:, :2], rcond=None)
    res = np.abs(M @ sol - e[:, :2]).max()
    return dict(per_feature=out, lines_enu=lines_enu, dtm=dtm_meta, utm_to_enu_affine=sol.tolist(), utm_to_enu_affine_max_resid_m=float(res))


def utm_of(sol, x, y):
    """ENU xy -> UTM33 via inverse of the fitted affine (display only)."""
    Mx = np.array(sol)
    A2 = Mx[:2].T
    t0 = Mx[2]
    return np.linalg.solve(A2, np.array([x, y]) - t0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True, choices=("ber", "rot"))
    ap.add_argument("--release", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--source", action="store_true", help="stage B (Bergen): cross-check vs raw NVDB/DTM")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args()
    rel = Path(args.release)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sc = A.load_scene(rel, {}, check_products=False)
    R = stage_a(sc, args.region)
    B = None
    if args.source and args.region == "ber":
        try:
            B = stage_b(sc, rel, A)
        except Exception as ex:                                      # noqa: BLE001  (recorded, never silent)
            R["stage_b_error"] = f"{type(ex).__name__}: {ex}"
    arr = R.pop("_arrays")
    R.pop("_cluster_arrays")
    cl = None
    # re-derive clusters (arrays were popped for JSON); keep the object around
    cl = _clusters(arr)
    pf = B["per_feature"] if B else {}
    lines = []
    lines.append("## Validator definition and reproduction\n")
    lines.append("```\n" + json.dumps(R["validator_reproduction"], indent=1, sort_keys=True) + "\n```\n")
    for k, v in R["tables"].items():
        lines.append(f"### {k}\n\n{v}\n")
    # source evidence per feature, area-weighted over over-limit triangles
    if pf:
        S = arr["S"]
        over = arr["over"]
        ar = arr["ar"]
        fid_of = np.array(sc.fids, dtype=object)
        ev = collections.OrderedDict()

        def per_tri(key):
            v = np.full(len(S), np.nan)
            for fi in np.unique(S):
                r = pf.get(sc.fids[fi])
                if r is not None:
                    v[S == fi] = r[key]
            return v
        tn, td, tm, tx = per_tri("nvdb_win_max"), per_tri("dtm_win_max"), per_tri("mesh_win_max"), per_tri("cross_mesh_p95")
        covered = np.isfinite(tn) | np.isfinite(td)
        rows = []
        for nm, v in (("NVDB centreline Z (20 m window max |grade|)", tn), ("DTM along NVDB centreline", td), ("delivered mesh along centreline", tm)):
            ok = np.isfinite(v)
            rows.append((nm, f(ar[over & ok].sum(), 0), f(ar[over & ok & (v > LIMIT)].sum(), 0), f(ar[over & ok & (v <= LIMIT)].sum(), 0),
                         f(ar[over & ok & (v > 2 * LIMIT)].sum(), 0)))
        # ---- per-triangle offset from, and gradient components along/across, the feature's own NVDB centreline
        dcl = np.full(len(S), np.nan)
        glc = np.full(len(S), np.nan)
        gtc = np.full(len(S), np.nan)
        gA = sc.planes()[0][arr["t"]]
        gB = sc.planes()[1][arr["t"]]
        for fid_, enu_ in B["lines_enu"].items():
            fi = sc.fids.index(fid_)
            k = np.flatnonzero(S == fi)
            if not len(k) or len(enu_) < 2:
                continue
            ln = shapely.linestrings(enu_)
            pts = shapely.points(arr["C"][k, :2])
            loc_ = shapely.line_locate_point(ln, pts)
            p1 = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.maximum(loc_ - 0.5, 0)))
            p2 = shapely.get_coordinates(shapely.line_interpolate_point(ln, loc_ + 0.5))
            tv = p2 - p1
            tv = tv / np.maximum(np.hypot(tv[:, 0], tv[:, 1]), 1e-9)[:, None]
            dcl[k] = shapely.distance(ln, pts)
            glc[k] = np.abs(gA[k] * tv[:, 0] + gB[k] * tv[:, 1])
            gtc[k] = np.abs(-gA[k] * tv[:, 1] + gB[k] * tv[:, 0])
        okc = np.isfinite(dcl)
        steepm = arr["steep"]
        rows = []
        for lo, hi in ((0, 1.0), (1.0, 2.0), (2.0, 3.0), (3.0, 4.0), (4.0, 1e9)):
            m = okc & (dcl >= lo) & (dcl < hi)
            if m.any():
                rows.append((f"{lo:g} - {hi:g}" if hi < 1e8 else f">= {lo:g}", f(ar[m].sum(), 0), f(ar[m & over].sum(), 0), f(100 * ar[m & over].sum() / ar[m].sum()),
                             f(ar[m & steepm].sum(), 0), f(100 * ar[m & steepm].sum() / ar[m].sum()), f(wq(arr["g"][m], ar[m], .5), 3)))
        R["offset_bands"] = md(rows, ["plan offset from NVDB centreline m", "road area m2", "over 0.15 m2", "% over", ">45deg m2", "% >45deg", "median grade"])
        lines.append("### offset_bands (class=road features with a source NVDB segment)\n\n" + R["offset_bands"] + "\n")
        rows = []
        mo = okc & over
        both = mo & (glc > LIMIT) & (gtc > LIMIT)
        lo_ = mo & (glc > LIMIT) & (gtc <= LIMIT)
        la_ = mo & (glc <= LIMIT) & (gtc > LIMIT)
        nei = mo & (glc <= LIMIT) & (gtc <= LIMIT)
        for nm, m in (("longitudinal only", lo_), ("lateral (cross) only", la_), ("both > 0.15", both), ("neither component > 0.15 (|g| > 0.15 from combination)", nei)):
            rows.append((nm, f(ar[m].sum(), 0), f(100 * ar[m].sum() / ar[mo].sum()), f(ar[m & steepm].sum(), 0)))
        R["long_lat_centreline"] = md(rows, ["over-limit road area, components along / across the NVDB centreline tangent", "area m2", "% of over-limit", ">45deg m2"])
        lines.append("### long_lat_centreline\n\n" + R["long_lat_centreline"] + "\n")
        # agreement PCA axis vs centreline for the taxonomy classes
        rows = []
        for tname in ("L_steep_longitudinal", "X_cross_slope", "M_steep_axis_undetermined", "N_micro_relief_macro_flat"):
            m = okc & (arr["tax"] == tname)
            if m.any():
                rows.append((tname, f(ar[m].sum(), 0), f(ar[m & (glc > LIMIT) & (gtc <= LIMIT)].sum(), 0), f(ar[m & (glc <= LIMIT) & (gtc > LIMIT)].sum(), 0), f(ar[m & (glc > LIMIT) & (gtc > LIMIT)].sum(), 0)))
        lines.append("### taxonomy_vs_centreline_components\n\n" + md(rows, ["taxonomy (PCA axis)", "area m2", "centreline: long only", "lat only", "both"]) + "\n")
        # street table
        sa = collections.defaultdict(lambda: dict(over=0.0, steep=0.0, area=0.0, feats=set(), cx=0.0, cy=0.0, len=0.0))
        for fi in np.unique(S):
            nm = sc.attrs[fi].get("src_adresse") or sc.attrs[fi].get("nvdb_name") or "-"
            m = S == fi
            d_ = sa[nm]
            d_["over"] += ar[m & over].sum(); d_["steep"] += ar[m & steepm].sum(); d_["area"] += ar[m].sum(); d_["feats"].add(fi)
            d_["cx"] += (arr["C"][m & over, 0] * ar[m & over]).sum(); d_["cy"] += (arr["C"][m & over, 1] * ar[m & over]).sum()
            r_ = pf.get(sc.fids[fi])
            d_["len"] += r_["length_m"] if r_ else 0.0
        rows = []
        for nm, d_ in sorted(sa.items(), key=lambda kv: (-kv[1]["over"], kv[0]))[:args.top + 5]:
            rr = [pf.get(sc.fids[fi]) for fi in d_["feats"] if pf.get(sc.fids[fi])]
            mx = lambda k: max((r_[k] for r_ in rr if r_[k] == r_[k]), default=float("nan"))
            rows.append((nm, len(d_["feats"]), f(d_["area"], 0), f(d_["over"], 0), f(100 * d_["over"] / d_["area"]), f(d_["steep"], 0),
                         f"({d_['cx'] / max(d_['over'], 1e-9):.0f}, {d_['cy'] / max(d_['over'], 1e-9):.0f})", f(d_["len"], 0),
                         f"{mx('nvdb_win_max'):.2f}", f"{mx('dtm_win_max'):.2f}", f"{mx('mesh_win_max'):.2f}", f"{mx('cross_mesh_p95'):.2f}"))
        R["streets"] = md(rows, ["street (NVDB adresse)", "feat", "road area m2", "over m2", "% over", ">45deg m2", "over-area centroid (E, N)", "centreline m", "max NVDB-Z win", "max DTM win", "max mesh win", "max mesh crossfall p95"])
        lines.append("### streets (aggregated by NVDB adresse, worst by over-limit area)\n\n" + R["streets"] + "\n")
        R["source_support_table"] = md(rows, ["feature-level evidence", "over-limit area with value m2", "feature value > 0.15 m2", "<= 0.15 m2", "> 0.30 m2"])
        lines.append("### source_support_table\n\n" + R["source_support_table"] + "\n")
        # per-feature: classification
        rows = []
        for tax in ("L_steep_longitudinal", "X_cross_slope", "N_micro_relief_macro_flat", "Q_poorly_conditioned", "S_structure_adjacent_or_own", "M_steep_axis_undetermined"):
            m = (arr["tax"] == tax)
            ok = np.isfinite(tn)
            rows.append((tax, f(ar[m].sum(), 0), f(ar[m & ok & (tn > LIMIT)].sum(), 0), f(ar[m & ok & (td > LIMIT)].sum(), 0), f(ar[m & ok & (tm > LIMIT)].sum(), 0),
                         f(ar[m & np.isfinite(tx) & (tx > LIMIT)].sum(), 0)))
        R["tax_vs_source"] = md(rows, ["taxonomy", "area m2", "NVDB-Z window > 0.15", "DTM window > 0.15", "mesh window > 0.15", "mesh crossfall p95 > 0.15"])
        lines.append("### tax_vs_source\n\n" + R["tax_vs_source"] + "\n")
        # lengths
        L = sum(r["length_m"] for r in pf.values())
        def lsum(key, thr=LIMIT):
            return sum(r["length_m"] for r in pf.values() if r[key] == r[key] and r[key] > thr)
        rows = [("road features with a source NVDB segment", len(pf), f(L, 0)),
                ("NVDB-Z window max > 0.15", sum(1 for r in pf.values() if r["nvdb_win_max"] > LIMIT), f(lsum("nvdb_win_max"), 0)),
                ("DTM window max > 0.15", sum(1 for r in pf.values() if r["dtm_win_max"] > LIMIT), f(lsum("dtm_win_max"), 0)),
                ("delivered mesh window max > 0.15", sum(1 for r in pf.values() if r["mesh_win_max"] > LIMIT), f(lsum("mesh_win_max"), 0)),
                ("delivered mesh crossfall p95 > 0.15", sum(1 for r in pf.values() if r["cross_mesh_p95"] > LIMIT), f(lsum("cross_mesh_p95"), 0)),
                ("DTM crossfall p95 (at +-off) > 0.15", sum(1 for r in pf.values() if r["cross_dtm_p95"] > LIMIT), f(lsum("cross_dtm_p95"), 0))]
        R["lengths_table"] = md(rows, ["centreline length measure (20 m windows, 2 m step; crossfall at +-min(2 m, 0.35 w))", "features", "centreline m"])
        lines.append("### lengths_table\n\n" + R["lengths_table"] + "\n")
    # clusters
    crow = []
    cdet = []
    for k, c in enumerate(cl[:args.top], 1):
        ti = c["idx"]
        w = arr["ar"][ti]
        xs = arr["C"][ti]
        S = arr["S"][ti]
        fa = collections.Counter()
        for fi, ww in zip(S, w):
            fa[fi] += ww
        top = fa.most_common(6)
        tx = collections.Counter()
        for tname, ww in zip(arr["tax"][ti], w):
            tx[tname] += ww
        cx_, cy_ = float((xs[:, 0] * w).sum() / w.sum()), float((xs[:, 1] * w).sum() / w.sum())
        classes = collections.Counter()
        for fi, ww in zip(S, w):
            classes[str(sc.cls[fi])] += ww
        tv = collections.Counter()
        for fi, ww in zip(S, w):
            tv[sc.attrs[fi].get("src_type_veg") or str(sc.cls[fi])] += ww
        street = collections.Counter()
        for fi, ww in zip(S, w):
            street[sc.attrs[fi].get("src_adresse") or sc.attrs[fi].get("nvdb_name") or "-"] += ww
        g_ = arr["g"][ti]
        row = dict(rank=k, over_area=float(w.sum()), steep_area=float(w[arr["steep"][ti]].sum()), n_tri=int(len(ti)), features=len(fa), cx=cx_, cy=cy_,
                   bbox=[float(xs[:, 0].min()), float(xs[:, 1].min()), float(xs[:, 0].max()), float(xs[:, 1].max())],
                   top_fids=[sc.fids[i] for i, _ in top], classes={a: float(b_) for a, b_ in classes.items()},
                   type_veg={a: float(b_) for a, b_ in tv.most_common(3)}, streets=[(a, float(b_)) for a, b_ in street.most_common(3)],
                   tax={a: float(b_) for a, b_ in tx.most_common()}, g_med=wq(g_, w, .5), g_p95=wq(g_, w, .95), g_max=float(g_.max()),
                   macro_med=wq(arr["macro"][ti], w, .5), poor_share=float(w[arr["poor"][ti]].sum() / w.sum()),
                   struct_share=float(w[arr["near_struct"][ti]].sum() / w.sum()))
        if pf:
            ws = [(ww, pf.get(sc.fids[fi])) for fi, ww in fa.items()]
            def wm(key, op=max):
                v = [r[key] for _, r in ws if r is not None and r[key] == r[key]]
                return op(v) if v else float("nan")
            row["src"] = dict(nvdb_win_max=wm("nvdb_win_max"), dtm_win_max=wm("dtm_win_max"), mesh_win_max=wm("mesh_win_max"),
                              cross_mesh_p95=wm("cross_mesh_p95"), cross_dtm_p95=wm("cross_dtm_p95"),
                              len_m=sum(r["length_m"] for _, r in ws if r is not None))
        crow.append(row)
    R["clusters"] = crow
    R["clusters_total"] = len(cl)
    # JSON (no numpy)
    jr = {k: v for k, v in R.items() if k != "tables"}
    jr["stage_b"] = None if not B else {k: v for k, v in B.items() if k not in ("per_feature", "lines_enu")}
    jr["stage_b_per_feature"] = pf
    (out / f"terr3a_{args.region}.json").write_text(json.dumps(jr, indent=1, sort_keys=True, default=float))
    # tables for clusters
    rows = []
    for r in crow:
        rows.append((r["rank"], f"({r['cx']:.0f}, {r['cy']:.0f})", f"{r['bbox'][0]:.0f}..{r['bbox'][2]:.0f} / {r['bbox'][1]:.0f}..{r['bbox'][3]:.0f}",
                     f(r["over_area"], 0), f(r["steep_area"], 0), r["features"], f"{r['g_med']:.2f}/{r['g_p95']:.2f}/{r['g_max']:.2f}",
                     ", ".join(f"{k.split('_')[0]}:{100 * v / r['over_area']:.0f}%" for k, v in r["tax"].items()),
                     "; ".join(f"{a} {b_:.0f}" for a, b_ in r["streets"]), ", ".join(x[-5:] for x in r["top_fids"][:4])))
    lines.append(f"### clusters (15 m cell 8-connected components of over-limit triangles; {len(cl)} total; top {args.top})\n\n" +
                 md(rows, ["#", "centroid (E, N) m", "bbox E / N m", "over m2", ">45deg m2", "feat", "grade p50/p95/max", "taxonomy share", "streets (m2)", "top fids (last 5)"]) + "\n")
    if pf:
        rows = []
        for r in crow:
            s = r["src"]
            rows.append((r["rank"], f"{s['nvdb_win_max']:.2f}", f"{s['dtm_win_max']:.2f}", f"{s['mesh_win_max']:.2f}", f"{s['cross_mesh_p95']:.2f}", f"{s['cross_dtm_p95']:.2f}",
                         f(s["len_m"], 0), f"{r['macro_med']:.2f}", f(100 * r["poor_share"], 0), f(100 * r["struct_share"], 0)))
        lines.append("### cluster source evidence (max over member features of the 20 m window grade)\n\n" +
                     md(rows, ["#", "NVDB-Z", "DTM", "mesh", "mesh crossfall p95", "DTM crossfall p95", "member centreline m", "median macro grade", "% area poor tri", "% area near structure"]) + "\n")
    # worst features
    rows = []
    for r in R["features_over"][:args.top]:
        p = pf.get(r["fid"], {})
        rows.append((r["fid"], r["cls"], r["type_veg"], r["name"], f(r["area"], 0), f(r["over"], 0), f(100 * r["over"] / r["area"], 0), f(r["steep"], 0), f"{r['gmax']:.2f}", f"{r['g50']:.2f}",
                     f"{r['elong']:.1f}", f"{p.get('nvdb_win_max', float('nan')):.2f}", f"{p.get('dtm_win_max', float('nan')):.2f}", f"{p.get('mesh_win_max', float('nan')):.2f}",
                     f"{p.get('cross_mesh_p95', float('nan')):.2f}"))
    lines.append("### worst features by over-limit area\n\n" + md(rows, ["feature id", "class", "type_veg", "name/address", "area m2", "over m2", "% over", ">45deg m2", "max g", "median g", "elong",
                                                                       "NVDB-Z win", "DTM win", "mesh win", "mesh cross p95"]) + "\n")
    if B:
        lines.append(f"stage B: UTM33->ENU affine max residual over the region {B['utm_to_enu_affine_max_resid_m']:.4f} m (plan mapping only; DTM sampled in UTM; mesh sampled in ENU)\n")
    if "stage_b_error" in R:
        lines.append(f"stage B ERROR: {R['stage_b_error']}\n")
    (out / f"terr3a_{args.region}_tables.md").write_text("\n".join(lines))
    print(f"wrote {out}/terr3a_{args.region}.json and _tables.md; clusters {len(cl)}")


def _clusters(arr):
    ar, over, C = arr["ar"], arr["over"], arr["C"]
    oi = np.flatnonzero(over)
    cx = np.floor(C[oi, 0] / CLUSTER_CELL_M).astype(int)
    cy = np.floor(C[oi, 1] / CLUSTER_CELL_M).astype(int)
    cells = {}
    for k, (x, y) in enumerate(zip(cx, cy)):
        cells.setdefault((int(x), int(y)), []).append(k)
    par = {c: c for c in cells}

    def find(c):
        while par[c] != c:
            par[c] = par[par[c]]
            c = par[c]
        return c
    for (x, y) in sorted(cells):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if n in cells:
                    ra, rb = find((x, y)), find(n)
                    if ra != rb:
                        par[max(ra, rb)] = min(ra, rb)
    comp = collections.defaultdict(list)
    for c, ks in cells.items():
        comp[find(c)].extend(ks)
    cl = []
    for root, ks in comp.items():
        idx = oi[np.array(sorted(ks))]
        cl.append(dict(idx=idx, area=float(ar[idx].sum())))
    cl.sort(key=lambda c: (-c["area"], int(c["idx"][0])))
    return cl


if __name__ == "__main__":
    main()
