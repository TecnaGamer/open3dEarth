"""LANDING_CROSSCHECK (VAL-2): bridge-landing steps measured from the DELIVERED collision product at the landing
population the release itself declares (manifest scene.report), independently of compiler/real/continuity.py, and
compared with the values M2-b claimed in handoffs/M2-b-4.md (recorded below as CLAIMS; claims are data, not policy).

Step source: the continuity joint samples (every boundary vertex + edge midpoint of both sides of each deck/road joint,
exact max at vertices, DEDUCED in continuity.py), restricted to deck/road joints: deck = level >= 1 surface of class
bridge_structure / deck_surface / road / road_verge; road = class road at level 0 (the M2-b populations).
Rotterdam: stations = scene.report.landing_points_mm (RD mm). Per station: max |dz| of joint samples within
landing_station_r_m (M2-b used 0.6 m) and within half the station spacing (0.25 m); stations chained <= 1.5 m apart
form one landing end. Samples nearer to an elevated-end station (elevated_end_points_mm) are reported separately, as
M2-b did (decision O accepted that population provisionally).
Bergen: ends = scene.report.deck_ends[].ends[] with status landing / partial_landing (UTM mm end point = centreline
crossing). Per end: |dz| at the joint sample nearest the end point, max |dz| over joint samples within half the deck
width (cap-wide), and the plan gap from the end point to the nearest level-0 road surface."""
from __future__ import annotations

import numpy as np
import shapely

from . import continuity
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub
from . import sources as S

CHECK_ID = "landing_crosscheck"
CHECK_VERSION = "landing_crosscheck@1"
POLICY_FIELDS = ("vertical_sin", "joint_eps_m", "step_max_m", "landing_station_r_m", "passage_clearance_m")
CLAIMS = {   # handoffs/M2-b-4.md (claimed by M2-b; LOCAL-MEASURED there with compiler/real/continuity.py)
    "rotterdam_slice1": {"landing_ends": 20, "landing_max_abs_step_mm": 37,
                         "run_end_samples_mm": [187, 68, 232]},
    "bergen_slice1": {"full_landing_centreline_abs_step_mm": {"Nygårdstangen II Venstre": 1, "Nonnekloppen": 5},
                      "full_landing_cap_max_abs_step_mm": 50,
                      "partial_landing_step_range_mm": [-40, 49]},
}
DECK = ("bridge_structure", "deck_surface", "road", "road_verge")


def deck_road_samples(scene, policy):
    s = continuity.samples(scene, policy)
    f, seg, si, sj = s["f"], s["seg"], s["si"], s["sj"]
    fa, fb = f[seg[si]], f[sj]
    lv, cl = scene.level, scene.cls

    def deck(i):
        return (lv[i] >= 1) & np.isin(cl[i], list(DECK))

    def road(i):
        return (lv[i] == 0) & (cl[i] == "road")
    k = (deck(fa) & road(fb)) | (road(fa) & deck(fb))
    P = s["P"][si[k]]
    dz = np.where(deck(fa[k]), s["dz"][k], -s["dz"][k])           # signed deck - road
    dk = np.where(deck(fa[k]), fa[k], fb[k])
    return P, dz, dk


def _near(points_xy, P, r):
    if not len(P) or not len(points_xy):
        return np.zeros(0, int), np.zeros(0, int)
    tree = shapely.STRtree(shapely.points(P[:, :2]))
    return tree.query(shapely.points(points_xy), predicate="dwithin", distance=r)


def _chain(xy, link):
    n = len(xy)
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    if n:
        a, b = shapely.STRtree(shapely.points(xy)).query(shapely.points(xy), predicate="dwithin", distance=link)
        for x, y in zip(a, b):
            parent[find(x)] = find(y)
    return np.array([find(i) for i in range(n)])


def run(scene, policy) -> list:
    region = scene.meta.get("region")
    rep = scene.meta.get("scene_report") or {}
    if region not in S.REGIONS:
        return [sub("landing_steps", NOT_CHECKED, reason=f"no source CRS known for region {region!r}")]
    to = S.ToFrame(scene.meta["frame_record"], S.REGIONS[region]["crs"])
    P, dz, dk = deck_road_samples(scene, policy)
    if "landing_points_mm" in rep:
        return [_stations(scene, policy, to, rep, P, dz, region)]
    if "deck_ends" in rep:
        return [_bergen(scene, policy, to, rep, P, dz, dk, region)]
    return [sub("landing_steps", NOT_CHECKED, reason="the release declares no landing population")]


def _stations(scene, policy, to, rep, P, dz, region):
    lp = np.asarray(rep["landing_points_mm"], float).reshape(-1, 3)
    ep = np.asarray(rep.get("elevated_end_points_mm", []), float).reshape(-1, 4)[:, :3] if rep.get("elevated_end_points_mm") \
        else np.zeros((0, 3))
    L = to.enu(lp[:, 0] / 1000, lp[:, 1] / 1000)[:, :2]
    E = to.enu(ep[:, 0] / 1000, ep[:, 1] / 1000)[:, :2] if len(ep) else np.zeros((0, 2))
    r = policy.landing_station_r_m
    a, b = _near(L, P, r)
    # a sample belongs to its nearest classified station; samples nearer an elevated-end station are run-end samples
    dL = np.hypot(*(P[b, :2] - L[a]).T)
    if len(E) and len(b):
        ne = shapely.STRtree(shapely.points(E)).nearest(shapely.points(P[b, :2]))
        dE = np.hypot(*(P[b, :2] - E[ne]).T)
    else:
        dE = np.full(len(b), np.inf)
    run_end = dE < dL
    st_max = np.full(len(L), np.nan)
    st_max25 = np.full(len(L), np.nan)
    ok = ~run_end
    if ok.any():
        np.fmax.at(st_max, a[ok], np.abs(dz[b[ok]]))
        k = ok & (dL <= 0.25)
        np.fmax.at(st_max25, a[k], np.abs(dz[b[k]]))
    grp = _chain(L, 1.5)
    ends = []
    for g in np.unique(grp):
        m = grp == g
        v = st_max[m]
        has = np.isfinite(v)
        c = L[m].mean(axis=0)
        re = run_end & np.isin(a, np.flatnonzero(m))
        ends.append({"stations": int(m.sum()), "stations_with_joint": int(has.sum()),
                     "max_abs_step_mm": float(np.nanmax(v) * 1000) if has.any() else None,
                     "max_abs_step_at_station_mm": float(np.nanmax(st_max25[m]) * 1000) if np.isfinite(st_max25[m]).any()
                     else None,
                     "run_end_samples": int(re.sum()),
                     "run_end_max_abs_step_mm": float(np.abs(dz[b[re]]).max() * 1000) if re.any() else None,
                     "at": loc(*c)})
    vals = [e["max_abs_step_mm"] for e in ends if e["max_abs_step_mm"] is not None]
    over = [e for e in ends if e["max_abs_step_mm"] is not None and e["max_abs_step_mm"] > policy.step_max_m * 1000]
    claim = CLAIMS.get(region, {})
    mx = max(vals) if vals else None
    consistent = mx is not None and claim.get("landing_max_abs_step_mm") is not None and \
        mx <= claim["landing_max_abs_step_mm"] + 1.0
    meas = {"landing_stations": int(len(L)), "stations_without_joint_within_r": int(np.isnan(st_max).sum()),
            "ends": len(ends), "ends_with_joint": len(vals), "max_abs_step_mm": mx,
            "ends_over_step_max": len(over), "run_end_samples": int(run_end.sum()),
            "run_end_max_abs_step_mm": float(np.abs(dz[b[run_end]]).max() * 1000) if run_end.any() else None,
            "claim": claim, "claim_consistent": bool(consistent),
            "deck_road_joint_samples": int(len(P)),
            "all_deck_road_joint_max_abs_step_mm": float(np.abs(dz).max() * 1000) if len(dz) else None}
    rows = [finding([], **e) for e in sorted(ends, key=lambda e: -(e["max_abs_step_mm"] or -1))]
    return sub("landing_steps", FAIL if (over or not consistent) else PASS, meas, rows)


def _bergen(scene, policy, to, rep, P, dz, dk, region):
    roads = (scene.level == 0) & (scene.cls == "road")
    rmask = roads[scene.S] & scene.up_mask(policy)
    rows = []
    claim = CLAIMS.get(region, {})
    for d in rep["deck_ends"]:
        width = None
        for i in np.flatnonzero(scene.cls == "bridge_structure"):
            if any(k[1] == str(d.get("key")) for k in scene.ext[i]):
                w = scene.attrs[i].get("width_mm")
                width = w / 1000 if isinstance(w, (int, float)) else None
        for e in d.get("ends", []):
            if e.get("status") not in ("landing", "partial_landing"):
                continue
            xy = to.enu(e["end"][0] / 1000, e["end"][1] / 1000)[:2]
            R = 0.5 * (width or 7.0) + policy.joint_eps_m          # the end cap (corners included), not the sides
            a, b = _near(np.array([xy]), P, R)
            rec = {"bridge": d.get("name"), "key": d.get("key"), "status": e["status"],
                   "declared_dz_mm": [e.get("dz_min_mm"), e.get("dz_max_mm")], "at": loc(*xy), "cap_radius_m": R}
            if len(b):
                dd = np.hypot(*(P[b, :2] - xy).T)
                j = b[np.argmin(dd)]
                rec.update(nearest_sample_dist_m=float(dd.min()), centreline_step_mm=float(dz[j] * 1000),
                           cap_max_abs_step_mm=float(np.abs(dz[b]).max() * 1000), cap_samples=int(len(b)),
                           cap_steps_over_limit=int((np.abs(dz[b]) > policy.step_max_m).sum()))
            else:
                rec.update(nearest_sample_dist_m=None, centreline_step_mm=None, cap_max_abs_step_mm=None, cap_samples=0)
            pi, ti, z = scene.surfaces_near(np.array([xy]), 3.0, rmask)
            if len(ti):
                gap = shapely.distance(shapely.Point(xy), shapely.union_all(scene.tri_polys()[0][ti]))
                rec["gap_to_road_m"] = float(gap)
            else:
                rec["gap_to_road_m"] = None
            rows.append(finding([], **rec))
    full = [r for r in rows if r["status"] == "landing"]
    part = [r for r in rows if r["status"] == "partial_landing"]
    disc = []
    for name, v in claim.get("full_landing_centreline_abs_step_mm", {}).items():
        mine = [r["centreline_step_mm"] for r in full if r["bridge"] == name and r["centreline_step_mm"] is not None]
        disc.append({"bridge": name, "claimed_abs_mm": v, "measured_mm": mine,
                     "consistent": bool(mine) and all(abs(m) <= abs(v) + 5.0 for m in mine)})
    cap = [r["cap_max_abs_step_mm"] for r in full if r["cap_max_abs_step_mm"] is not None]
    cap_ok = bool(cap) and max(cap) <= claim.get("full_landing_cap_max_abs_step_mm", 50) + 1.0
    pr = claim.get("partial_landing_step_range_mm", [None, None])
    pc = [r["centreline_step_mm"] for r in part if r["centreline_step_mm"] is not None]
    part_ok = bool(pc) and pr[0] is not None and min(pc) >= pr[0] - 5.0 and max(pc) <= pr[1] + 5.0
    over = [r for r in full if (r.get("cap_max_abs_step_mm") or 0) > policy.step_max_m * 1000]
    meas = {"landing_ends": len(full), "partial_landing_ends": len(part),
            "full_cap_max_abs_step_mm": max(cap) if cap else None,
            "partial_centreline_step_range_mm": [min(pc), max(pc)] if pc else None,
            "partial_cap_max_abs_step_mm": max((r["cap_max_abs_step_mm"] for r in part if r["cap_max_abs_step_mm"] is not None),
                                              default=None),
            "max_gap_to_road_m": max((r["gap_to_road_m"] for r in rows if r["gap_to_road_m"] is not None), default=None),
            "claim": claim, "claim_centreline": disc, "claim_cap_consistent": cap_ok,
            "claim_partial_consistent": part_ok,
            "note": "partial landings are judged per station by the scene; their cap-wide max includes stations the "
                    "scene classifies as elevated (reported, not failed)"}
    bad = over or not cap_ok or not all(d["consistent"] for d in disc) or not part_ok
    return sub("landing_steps", FAIL if bad else PASS, meas, rows)
