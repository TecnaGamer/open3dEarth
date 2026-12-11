#!/usr/bin/env python3
"""CV-8 scoring against research/places/cv8/PREREG.md (bars in section 3). Run: <data>/envs/py/bin/python score.py <place> <out.json>
place: fells | rotterdam. Deterministic (seed 8 only for the wrong-building control); output canonical JSON rounded to 0.001."""
import json, os, sys
import numpy as np, shapely
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
import colour_facts as CF
P = CF.P
DATA = CF.DATA
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def lab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    X = c @ np.array([0.4124564, 0.3575761, 0.1804375]) / 0.95047
    Yv = c @ np.array([0.2126729, 0.7151522, 0.0721750])
    Z = c @ np.array([0.0193339, 0.1191920, 0.9503041]) / 1.08883
    f = lambda t: np.where(t > 216 / 24389, np.cbrt(t), (24389 / 27 * t + 16) / 116)
    fx, fy, fz = f(X), f(Yv), f(Z)
    return np.stack([116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)], -1)


def dE(a, b): return np.linalg.norm(lab(a) - lab(b), axis=-1)
def luma(c): c = np.asarray(c, float); return 0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2]
def pct(x, q): return float(np.percentile(x, q)) if len(x) else float("nan")


def ranks(x):
    x = np.asarray(x, float); o = np.argsort(x, kind="stable"); r = np.empty(len(x)); r[o] = np.arange(len(x))
    for v in np.unique(x):
        m = x == v
        if m.sum() > 1: r[m] = r[m].mean()
    return r


def spearman(a, b):
    if len(a) < 3: return float("nan")
    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def auc(pos, neg):
    """P[pos > neg] + 0.5 ties"""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0: return float("nan")
    d = pos[:, None] - neg[None, :]
    return float(((d > 0).sum() + 0.5 * (d == 0).sum()) / d.size)


def stat(d):
    return {"n": int(len(d)), "median": pct(d, 50), "p90": pct(d, 90)}


def shift_geom(g, dx, dy): return shapely.transform(g, lambda a: a + np.array([dx, dy]))


def ident(A, B, seed=8):
    """A, B (n,3) half colours. -> AUC identification, median wrong-building dE, split-half stats"""
    LA, LB = lab(A), lab(B); D = np.linalg.norm(LA[:, None] - LB[None], axis=-1); n = len(A)
    own = np.diag(D).copy(); Do = D.copy(); np.fill_diagonal(Do, np.nan)
    less = (own[:, None] < Do).sum(1) + 0.5 * (own[:, None] == Do).sum(1)
    return float(np.mean(less / (n - 1)))


def wrong(full, seed=8):
    rng = np.random.default_rng(seed); n = len(full); j = (np.arange(n) + 1 + rng.integers(0, n - 1, n)) % n
    return dE(full, full[j])


def feature_table(raster, items, mk, kind, min_len_ok, excl):
    """items: {key: geom or mask-maker}; returns dict key -> dict(full, h0, h1, s1, s2, i2) colours (None if missing)"""
    pass


def eval_roofs(raster, g, excl, min_half=3.0):
    rows = {}
    for k, pg in sorted(g.buildings.items()):
        if not CF.building_ok(pg, excl, raster): continue
        ins = shapely.buffer(pg, -P["roof_inset_m"]); r = {}
        f = CF.sample(raster, ins, "roof"); r["full"] = f[0] if f else None
        for h in (0, 1):
            q = CF.sample(raster, ins, "roof", half=h, min_area=min_half); r[f"h{h}"] = q[0] if q else None
        for m in (1, 2):
            for di, (dx, dy) in enumerate(DIRS):
                q = CF.sample(raster, shapely.buffer(shift_geom(pg, dx * m, dy * m), -P["roof_inset_m"]), "roof")
                r[f"s{m}_{di}"] = q[0] if q else None
        q = CF.sample(raster, shapely.buffer(pg, -2.0), "roof"); r["i2"] = q[0] if q else None
        rows[k] = r
    return rows


def eval_roads(raster, g, excl, kind, items, min_half=3.0, lidar=None):
    rows = {}; kc = [0, 0, 0, 0]
    for k, it in sorted(items.items()):
        geo = it["line"] if "line" in it else it["poly"]
        if geo.intersects(excl) or not CF.eligible_length(g, it, kind) or not raster.covers(geo): continue
        m = CF.road_mask(g, it, kind); r = {}
        f = CF.sample(raster, m, "road"); r["full"] = f[0] if f else None; r["cls"] = it["cls"]; r["surface"] = it.get("surface", it["cls"])
        for h in (0, 1):
            q = CF.sample(raster, m, "road", half=h, min_area=min_half); r[f"h{h}"] = q[0] if q else None
        for di, (dx, dy) in enumerate(DIRS):
            q = CF.sample(raster, CF.road_mask(g, it, kind, dx, dy), "road"); r[f"s1_{di}"] = q[0] if q else None
        if lidar is not None:
            cx, cy, rgb = raster.cells(m)
            if len(cx):
                col = ((cx - 362310.0) / 2).astype(int); row = ((4350160.0 - cy) / 2).astype(int)
                ok = (col >= 0) & (col < 300) & (row >= 0) & (row < 300)
                ok[ok] &= lidar["cov"][row[ok], col[ok]]
                keep = CF.keep_road(rgb, P)
                hi = np.zeros(len(cx), bool); hi[ok] = lidar["hi"][row[ok], col[ok]]
                kc[0] += int((ok).sum()); kc[1] += int((ok & hi).sum()); kc[2] += int((ok & keep).sum()); kc[3] += int((ok & keep & hi).sum())
        rows[k] = r
    return rows, kc


def split_stats(rows):
    ks = [k for k, r in rows.items() if r.get("h0") is not None and r.get("h1") is not None]
    A = np.array([rows[k]["h0"] for k in ks], float); B = np.array([rows[k]["h1"] for k in ks], float)
    d = dE(A, B); qa = np.array([CF.quant(a) for a in A]); qb = np.array([CF.quant(b) for b in B])
    within1 = float(np.mean(np.abs(qa - qb).max(1) <= 1)) if len(ks) else float("nan")
    out = {"n": len(ks), "dE_median": pct(d, 50), "dE_p90": pct(d, 90), "within1step": within1,
           "spearman_luma": spearman(luma(A), luma(B))}
    return out, ks, A, B


def shift_stats(rows, prefix, nd=4):
    d = []
    for k, r in rows.items():
        if r["full"] is None: continue
        for i in range(nd):
            s = r.get(f"{prefix}_{i}")
            if s is not None: d.append(float(dE(np.array(r["full"], float), np.array(s, float))))
    return stat(np.array(d))


def cross(rowsA, rowsB, key="full"):
    ks = [k for k in rowsA if k in rowsB and rowsA[k][key] is not None and rowsB[k][key] is not None]
    if len(ks) < 5: return {"n": len(ks)}
    A = np.array([rowsA[k][key] for k in ks], float); B = np.array([rowsB[k][key] for k in ks], float)
    ratio = np.median(A, 0) / np.maximum(np.median(B, 0), 1.0)
    d = dE(A, np.clip(B * ratio, 0, 255)); raw = dE(A, B)
    return {"n": len(ks), "ratio": [float(x) for x in ratio], "dE_median": pct(d, 50), "dE_p90": pct(d, 90),
            "raw_dE_median": pct(raw, 50), "spearman_luma": spearman(luma(A), luma(B))}


def roof_block(raster, g, excl, label):
    rows = eval_roofs(raster, g, excl)
    elig = len(rows); have = [k for k, r in rows.items() if r["full"] is not None]
    st, ks, A, B = split_stats(rows)
    full = np.array([rows[k]["full"] for k in ks], float)
    out = {"eligible": elig, "with_fact": len(have), "coverage": len(have) / max(elig, 1), "split": st,
           "auc_identification": ident(A, B) if len(ks) > 5 else float("nan"),
           "wrong_building_dE_median": pct(wrong(full), 50) if len(ks) > 5 else float("nan"),
           "shift1": shift_stats(rows, "s1", 4), "shift2": shift_stats(rows, "s2", 4)}
    out["wrong_over_split"] = out["wrong_building_dE_median"] / max(st["dE_median"], 1e-6)
    d2 = [float(dE(np.array(r["full"], float), np.array(r["i2"], float))) for r in rows.values() if r["full"] is not None and r["i2"] is not None]
    out["inset2_vs_inset1_dE"] = stat(np.array(d2))
    if len(ks) > 5:   # fixture-like control: permuted facts must fail identification
        rng = np.random.default_rng(8); perm = rng.permutation(len(ks))
        out["auc_identification_permuted_control"] = ident(A, B[perm])
    out["full_luma_pct"] = [pct(luma(np.array([rows[k]["full"] for k in have], float)), q) for q in (10, 50, 90)]
    return out, rows


def main():
    place, outp = sys.argv[1], sys.argv[2]
    res = {"place": place}
    if place == "fells":
        excl = CF.load_exclusion(f"{DATA}/build/tmp/cv2/private_mask_utm.wkt", 20.0); g = CF.fells_geometry()
        c = np.load(f"{DATA}/build/tmp/cv5/cache_fells.npz")
        lidar = {"hi": c["n_high"] >= 3, "cov": c["lidar_cov"]}
        sources = ["md", "naip"]
    else:
        excl = shapely.Polygon(); g = CF.rotterdam_geometry(); lidar = None; sources = ["pdok"]
    R = {}
    for s in sources:
        ras = CF.SOURCES[s]["load"](); res[s] = {}
        ro, rrows = roof_block(ras, g, excl, s); res[s]["roof"] = ro; R[(s, "roof")] = rrows
        for kind, items in (("road", g.carr), ("sidewalk", g.walks)):
            rows, kc = eval_roads(ras, g, excl, kind, items, lidar=lidar if s == "md" else None)
            R[(s, kind)] = rows
            have = [k for k, r in rows.items() if r["full"] is not None]
            st, ks, A, B = split_stats(rows)
            blk = {"eligible": len(rows), "with_fact": len(have), "coverage": len(have) / max(len(rows), 1), "split": st,
                   "shift1": shift_stats(rows, "s1", 4)}
            if kc[0]:
                blk["lidar"] = {"cells_in_cov": kc[0], "share_unfiltered_high": kc[1] / kc[0], "share_kept_high": kc[3] / max(kc[2], 1), "kept_cells": kc[2]}
            if place == "fells":
                if kind == "sidewalk":
                    L = lambda srf: [luma(rows[k]["full"]) for k in have if rows[k]["surface"] == srf]
                    RB = lambda srfs: [rows[k]["full"][0] - rows[k]["full"][2] for k in have if rows[k]["surface"] in srfs]
                    conc, asph = L("concrete"), L("asphalt")
                    blk["PO_concrete_vs_asphalt"] = {"n_concrete": len(conc), "n_asphalt": len(asph), "auc_luma": auc(conc, asph)}
                    brick, cc = RB(("paving_stones", "sett")), RB(("concrete",))
                    blk["PO_brick_vs_concrete_RminusB"] = {"n_brick": len(brick), "n_concrete": len(cc), "auc": auc(brick, cc)}
                    red = [k for k in have if rows[k]["full"][0] - rows[k]["full"][2] >= 15 and rows[k]["full"][0] > rows[k]["full"][1]]
                    blk["reddish_sidewalk_facts"] = {"n": len(red), "by_surface": {s_: sum(1 for k in red if rows[k]["surface"] == s_) for s_ in sorted({rows[k]["surface"] for k in red})}}
                    blk["RminusB_median_by_surface"] = {s_: pct(RB((s_,)), 50) for s_ in sorted({rows[k]["surface"] for k in have}) if len(RB((s_,))) >= 5}
                else:
                    a = [luma(rows[k]["full"]) for k in have if rows[k]["surface"] == "asphalt"]
                    cn = [luma(rows[k]["full"]) for k in have if rows[k]["surface"] == "concrete"]
                    blk["PO_carriageway_concrete_vs_asphalt_informational"] = {"n_concrete": len(cn), "n_asphalt": len(a), "auc_luma": auc(cn, a)}
            res[s][kind] = blk
    if place == "fells":
        res["cross"] = {"roof": cross(R[("md", "roof")], R[("naip", "roof")]), "road": cross(R[("md", "road")], R[("naip", "road")]),
                        "sidewalk": cross(R[("md", "sidewalk")], R[("naip", "sidewalk")])}
    def r3(o):
        if isinstance(o, float): return round(o, 3)
        if isinstance(o, dict): return {k: r3(v) for k, v in sorted(o.items())}
        if isinstance(o, (list, tuple)): return [r3(v) for v in o]
        return o
    open(outp, "w").write(json.dumps(r3(res), sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps(r3(res), indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
