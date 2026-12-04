"""LANDING_CROSSCHECK (VAL-2, rewritten EDGE-1): road/deck approach contacts measured on the DELIVERED collision and
visual products. The verdict derives from policy only (landing_step_interim_m, an INTERIM development tolerance; the
goal is a shared continuous boundary with no avoidable step). Historical construction claims (M2-b) are diagnostics
keyed by the manifest they were made for; they never set the status (M2-R2-04).

Contact geometry (explicitly matched): the continuity joint samples (every boundary vertex + edge midpoint of both
sides of each plan-coincident deck/road boundary pair; the max of a joint is exact at vertices, DEDUCED in
continuity.py). deck = level >= 1 surface of class bridge_structure / deck_surface / road / road_verge; road = class
road at level 0. Each sample is classified by policy, independently of the release's own landing rule:
  contact     |dz| < passage_clearance_m  (nothing can pass between: a road/deck contact; judged against the step)
  passage     |dz| >= passage_clearance_m (an overpass edge; its closure is wall_closure's job; reported)
Expected contacts (the population that must have matched geometry):
  - the release's declared landings (Rotterdam: scene.report.landing_points_mm chained <= 1.5 m into ends; Bergen:
    scene.report.deck_ends[].ends[] with status landing / partial_landing), and
  - independently, every deck/road joint crossed by a delivered road_centerline (NWB / NVDB) within
    landing_crossing_r_m that no declared end covers (undeclared crossing contacts).
Interval per expected end: EVERY contact sample within landing_station_r_m of any station of the end (Rotterdam) or
within the end cap (half the deck width + joint_eps_m around the end point; full AND partial caps, Bergen). No sample is
moved to another population by its distance to a station the release classified as elevated (M2-R2-03).
An expected end with no matched contact sample is UNRESOLVED and fails. Every end reports its full |dz| distribution
(min / median / p90 / max, sample count) for collision and visual.

Declared discontinuities: a deck or road feature may declare intentional physical discontinuities (expansion joints,
movable-bridge gaps) in attribute `declared_discontinuities` = JSON list of {"a": [x_mm, y_mm], "b": [x_mm, y_mm]
(source CRS, like landing_points_mm), "kind": "expansion_joint" | "physical_discontinuity", "max_step_mm": int,
"evidence": "<source reference>"}. A contact sample within discontinuity_r_m of a valid declaration of either side is
judged against the declared max_step_mm instead of the interim tolerance and is reported separately (count, length,
max). A declaration without evidence, with an unknown kind, or with max_step_mm >= passage clearance is invalid and
fails; a step above its declared bound fails. Declarations never remove a sample from the report."""
from __future__ import annotations

import json

import numpy as np
import shapely

from . import continuity
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub
from . import sources as S

CHECK_ID = "landing_crosscheck"
CHECK_VERSION = "landing_crosscheck@3"
POLICY_FIELDS = ("vertical_sin", "joint_eps_m", "landing_step_interim_m", "landing_step_status", "landing_station_r_m",
                 "passage_clearance_m", "landing_crossing_r_m", "discontinuity_r_m")
HISTORICAL_CLAIMS = {   # handoffs/M2-b-4.md, made for these manifests (diagnostic only, M2-R2-04)
    "rotterdam_slice1": {"manifest": "sha256:318bcf368e3b23eb0efa3c2e050f10104eb1e6f5e6843a0a0083008841c6dbc2",
                         "landing_ends": 20, "landing_max_abs_step_mm": 37, "run_end_samples_mm": [187, 68, 232]},
    "bergen_slice1": {"manifest": "sha256:c2cadbe87cef4edbf42350a52804ce514fe2fc08882654e4618fb733d3c1fe69",
                      "full_landing_centreline_abs_step_mm": {"Nygårdstangen II Venstre": 1, "Nonnekloppen": 5},
                      "full_landing_cap_max_abs_step_mm": 50, "partial_landing_step_range_mm": [-40, 49]},
}
DECK = ("bridge_structure", "deck_surface", "road", "road_verge", "footway")
DISCONTINUITY_KINDS = ("expansion_joint", "physical_discontinuity")


def deck_road_samples(scene, policy, with_pairs=False):
    """-> P (k,3) sample points, dz (deck - road, signed), dk deck feature, rd road feature, w sample weight (m of joint)."""
    s = continuity.samples(scene, policy)
    f, seg, si, sj = s["f"], s["seg"], s["si"], s["sj"]
    fa, fb = f[seg[si]], f[sj]
    lv, cl = scene.level, scene.cls

    def deck(i):
        return (lv[i] >= 1) & np.isin(cl[i], list(DECK))

    def road(i):
        return (lv[i] == 0) & np.isin(cl[i], ["road", "footway"])     # M3-T3: footway landings judged as before
    k = (deck(fa) & road(fb)) | (road(fa) & deck(fb))
    P = s["P"][si[k]]
    isd = deck(fa[k])
    dz = np.where(isd, s["dz"][k], -s["dz"][k])                    # signed deck - road
    dk = np.where(isd, fa[k], fb[k])
    rd = np.where(isd, fb[k], fa[k])
    L = np.hypot(*(s["B"][:, :2] - s["A"][:, :2]).T)[seg[si[k]]]
    w = 0.5 * L                                                    # vertex + midpoint per edge: half an edge each
    if with_pairs:                                                 # the matched triangles, to re-evaluate elsewhere
        ta, tb = s["tri"][seg[si[k]]], s["tri"][sj[k]]
        return P, dz, dk, rd, w, (isd, ta, tb, s["Q"][k])
    return P, dz, dk, rd, w


def visual_dz(vscene, P, pairs):
    """deck - road at the SAME matched sample pairs, evaluated on the visual vertices (same triangle indices; z is
    linear on each triangle, so this is the visual surface height at the collision sample's plan point)."""
    isd, ta, tb, Q = pairs
    za = vscene.z_on(ta, P[:, 0], P[:, 1])
    zb = vscene.z_on(tb, Q[:, 0], Q[:, 1])
    return np.where(isd, za - zb, zb - za)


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


def dist(v):
    """Distribution of |dz| in mm (None when empty)."""
    v = np.abs(np.asarray(v, float)) * 1000.0
    if not len(v):
        return None
    return {"n": int(len(v)), "min_mm": float(v.min()), "median_mm": float(np.median(v)),
            "p90_mm": float(np.percentile(v, 90)), "max_mm": float(v.max())}


def declared_discontinuities(scene, to, policy):
    """-> (segments [(feature index, LineString ENU, max_step_m, rec)], invalid findings)."""
    segs, bad = [], []
    for i, a in enumerate(scene.attrs):
        raw = a.get("declared_discontinuities")
        if not raw:
            continue
        try:
            recs = json.loads(raw) if isinstance(raw, str) else list(raw)
        except (TypeError, ValueError):
            bad.append(finding(scene.fids[i], problem="declared_discontinuities is not a JSON list"))
            continue
        for r in recs:
            why = []
            if not isinstance(r, dict):
                bad.append(finding(scene.fids[i], problem="declaration is not an object"))
                continue
            if r.get("kind") not in DISCONTINUITY_KINDS:
                why.append(f"kind {r.get('kind')!r} not in {DISCONTINUITY_KINDS}")
            if not str(r.get("evidence") or "").strip():
                why.append("no evidence")
            ms = r.get("max_step_mm")
            if not isinstance(ms, (int, float)) or ms < 0 or ms >= policy.passage_clearance_m * 1000:
                why.append(f"max_step_mm {ms!r} not in [0, passage clearance)")
            try:
                ab = to.enu(np.array([r["a"][0], r["b"][0]], float) / 1000, np.array([r["a"][1], r["b"][1]], float) / 1000)
            except (KeyError, IndexError, TypeError, ValueError):
                why.append("a / b missing or malformed")
                ab = None
            if why:
                bad.append(finding(scene.fids[i], problem="invalid declared discontinuity: " + "; ".join(why), record=r))
                continue
            segs.append((i, shapely.LineString(ab[:, :2]), float(ms) / 1000.0, r))
    return segs, bad


def classify(scene, policy, to, P, dz, dk, rd):
    """Per sample: contact (bool), declared bound (NaN if not declared), judged-bad (bool)."""
    contact = np.abs(dz) < policy.passage_clearance_m
    bound = np.full(len(P), np.nan)
    segs, bad = declared_discontinuities(scene, to, policy)
    for i, line, ms, _ in segs:
        on = ((dk == i) | (rd == i)) & (shapely.distance(line, shapely.points(P[:, :2])) <= policy.discontinuity_r_m)
        bound[on] = np.fmax(bound[on], ms)
    lim = np.where(np.isfinite(bound), bound + 5e-4, policy.landing_step_interim_m)
    over = contact & (np.abs(dz) > lim)
    return contact, bound, over, segs, bad


def run(scene, policy) -> list:
    region = scene.meta.get("region")
    rep = scene.meta.get("scene_report") or {}
    to = S.ToFrame(scene.meta["frame_record"], S.REGIONS[region]["crs"]) if region in S.REGIONS else \
        scene.meta.get("_to_frame")
    if to is None:
        return [sub("landing_steps", NOT_CHECKED, reason=f"no source CRS known for region {region!r}")]
    from .artifacts import visual_scene
    try:
        vis = visual_scene(scene)
    except Exception as e:                                     # visual is reported, never silently assumed equal
        vis = e
    return evaluate(scene, policy, to, rep, region, vis)


def evaluate(scene, policy, to, rep, region, vis=None) -> list:
    P, dz, dk, rd, w, pairs = deck_road_samples(scene, policy, with_pairs=True)
    contact, bound, over, segs, bad_decl = classify(scene, policy, to, P, dz, dk, rd)
    vis_ok = vis is not None and not isinstance(vis, Exception)
    dzv = visual_dz(vis, P, pairs) if vis_ok else None
    ends = []
    if "landing_points_mm" in rep:
        ends = _station_ends(policy, to, rep, P)
    elif "deck_ends" in rep:
        ends = _deck_ends(scene, policy, to, rep, P)
    covered = np.zeros(len(P), bool)
    rows = []
    for e in ends:
        idx = e.pop("_idx")
        c = idx[contact[idx]]
        covered[idx] = True
        judged = c[~np.isfinite(bound[c])]
        decl = c[np.isfinite(bound[c])]
        e.update(contact_samples=int(len(c)), passage_samples=int(len(idx) - len(c)),
                 collision=dist(dz[judged]), declared_discontinuity=dist(dz[decl]),
                 visual=dist(dzv[judged]) if dzv is not None else None,
                 steps_over_limit=int(over[c].sum()),
                 signed_range_mm=[float(dz[judged].min() * 1000), float(dz[judged].max() * 1000)] if len(judged) else None,
                 at_max=loc(*P[judged[np.argmax(np.abs(dz[judged]))]]) if len(judged) else None)
        e["status"] = "UNRESOLVED" if not len(c) else ("FAIL" if e["steps_over_limit"] else "PASS")
        rows.append(finding([], **e))
    # independent expectation: centreline crossings of deck/road contacts not covered by a declared end
    cross = _crossings(scene, policy, P) & contact & ~covered
    xrows = []
    if cross.any():
        g = _chain(P[cross, :2], 1.5)
        ci = np.flatnonzero(cross)
        for k in np.unique(g):
            j = ci[g == k]
            jj = j[~np.isfinite(bound[j])]
            xrows.append(finding([], kind="undeclared_crossing_contact", at=loc(*P[j].mean(axis=0)),
                                 deck=sorted({scene.fids[x] for x in dk[j]}), road=sorted({scene.fids[x] for x in rd[j]}),
                                 collision=dist(dz[jj]), visual=dist(dzv[jj]) if dzv is not None else None,
                                 steps_over_limit=int(over[j].sum()),
                                 status="FAIL" if over[j].any() else "PASS"))
    unresolved = [r for r in rows if r["status"] == "UNRESOLVED"]
    failing = [r for r in rows if r["status"] == "FAIL"]
    failing_x = [r for r in xrows if r["status"] == "FAIL"]
    dec = contact & np.isfinite(bound)
    per_end = [r["collision"]["max_mm"] for r in rows if r.get("collision")]
    meas = {
        "tolerance_m": policy.landing_step_interim_m, "tolerance_status": policy.landing_step_status,
        "expected_ends": len(rows), "unresolved_ends": len(unresolved), "failing_ends": len(failing),
        "undeclared_crossing_contacts": len(xrows), "failing_crossing_contacts": len(failing_x),
        "ends_max_abs_step_mm": dist(np.asarray(per_end) / 1000.0) if per_end else None,
        "max_abs_step_mm": max(per_end) if per_end else None,
        "visual_max_abs_step_mm": max((r["visual"]["max_mm"] for r in rows if r.get("visual")), default=None),
        "visual": "measured on visual.glb (float32)" if vis_ok else
                  (f"NOT_CHECKED: {vis}" if isinstance(vis, Exception) else "NOT_CHECKED: no visual product"),
        "deck_road_joint_samples": int(len(P)), "contact_samples": int(contact.sum()),
        "passage_samples": int((~contact).sum()),
        "all_contacts": dist(dz[contact & ~dec]),
        "all_contacts_over_limit_length_m": float(w[over & ~dec].sum()),
        "declared_discontinuities": {"valid": len(segs), "invalid": len(bad_decl), "samples": int(dec.sum()),
                                     "length_m": float(w[dec].sum()), "steps": dist(dz[dec]),
                                     "over_declared_bound": int((over & dec).sum())},
        "historical_claims": _claims(scene, region, rows),
    }
    allrows = sorted(rows, key=lambda r: -((r.get("collision") or {}).get("max_mm") or 1e9)) + xrows + bad_decl
    if not rows and not xrows:
        return [sub("landing_steps", NOT_CHECKED, meas, bad_decl,
                    reason="the release declares no landing population and no centreline crosses a deck/road contact")]
    st = FAIL if (unresolved or failing or failing_x or bad_decl or (over & dec).any()) else PASS
    return [sub("landing_steps", st, meas, allrows)]


def _station_ends(policy, to, rep, P):
    lp = np.asarray(rep["landing_points_mm"], float).reshape(-1, 3)
    L = to.enu(lp[:, 0] / 1000, lp[:, 1] / 1000)[:, :2]
    a, b = _near(L, P, policy.landing_station_r_m)
    grp = _chain(L, 1.5)
    ends = []
    for g in np.unique(grp):
        m = np.flatnonzero(grp == g)
        k = np.isin(a, m)
        ends.append({"kind": "declared_landing", "stations": int(len(m)),
                     "stations_without_contact_geometry": int(len(np.setdiff1d(m, a[k]))),
                     "at": loc(*L[m].mean(axis=0)), "_idx": np.unique(b[k])})
    return ends


def _deck_ends(scene, policy, to, rep, P):
    ends = []
    for d in rep["deck_ends"]:
        width = None
        for i in np.flatnonzero(scene.cls == "bridge_structure"):
            if any(k[1] == str(d.get("key")) for k in scene.ext[i]):
                wv = scene.attrs[i].get("width_mm")
                width = wv / 1000 if isinstance(wv, (int, float)) else None
        for e in d.get("ends", []):
            if e.get("status") not in ("landing", "partial_landing"):
                continue
            xy = to.enu(e["end"][0] / 1000, e["end"][1] / 1000)[:2]
            R = 0.5 * (width or 7.0) + policy.joint_eps_m          # the end cap (corners included)
            _, b = _near(np.array([xy]), P, R)
            ends.append({"kind": "declared_" + e["status"], "bridge": d.get("name"), "key": d.get("key"),
                         "declared_dz_mm": [e.get("dz_min_mm"), e.get("dz_max_mm")], "at": loc(*xy),
                         "cap_radius_m": R, "_idx": np.unique(b)})
    return ends


def _crossings(scene, policy, P):
    out = np.zeros(len(P), bool)
    idx = {f: i for i, f in enumerate(scene.fids)}
    lines = [shapely.LineString(v[:, :2]) for f, v in (scene.lines or {}).items()
             if len(v) >= 2 and f in idx and scene.cls[idx[f]] == "road_centerline"]
    if not lines or not len(P):
        return out
    ml = shapely.STRtree(lines)
    a, _ = ml.query(shapely.points(P[:, :2]), predicate="dwithin", distance=policy.landing_crossing_r_m)
    out[a] = True
    return out


def _claims(scene, region, rows):
    c = HISTORICAL_CLAIMS.get(region)
    if not c:
        return None
    man = (scene.meta.get("digests") or {}).get("manifest.json")
    mx = max((r["collision"]["max_mm"] for r in rows if r.get("collision")), default=None)
    return {"claim": c, "source": "handoffs/M2-b-4.md", "applies_to_this_manifest": man == c["manifest"],
            "measured_max_abs_step_mm_here": mx,
            "note": "diagnostic only: compared for the manifest the claim was made for; never affects status"}
