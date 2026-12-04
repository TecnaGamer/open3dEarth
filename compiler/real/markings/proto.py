"""MARK-1 prototype runner (read-only on releases and raw sources; writes only to --out).

  <venv>/python -I -B -m compiler.real.markings.proto bergen    --release <build dir> --out <dir>
  <venv>/python -I -B -m compiler.real.markings.proto rotterdam --release <build dir> --out <dir>

Bergen: the accepted REF-2 group Nonnekloppen (bru703759791): reference line = the same NVDB Bru + vegnett chain rule
as refline/sites.bergen_road (re-derived, in release ENU metres so s, t and dash lengths are true metres; UTM33 grid
scale at Bergen is ~1.003, DEDUCED), lanes = NVDB feltoversikt, support = the group's delivered approach + deck tops.
Rotterdam: one OSM way with lane tags over BGT 'rijbaan' carriageway faces of the release; junction zones at OSM
nodes shared with other vehicle ways. Edges of both = ray-cast to the delivered support union (the FINAL surface)."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely

from ... import canon
from ... import product_formats as PF
from ...coordinates import LocalFrame, geodetic_to_ecef, quantize_ecef
from ..refline.core import RefLine
from . import check as CK
from . import generate as G
from . import lanes as LN
from . import product as PR
from .drape import Surface

REPO = Path(__file__).resolve().parents[3]
DATA = Path("/home/tecnagamer/open3dearth-data")
VEHICLE = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "service",
           "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "busway", "living_street"}


def find_release(build):
    b = Path(build)
    if (b / "CURRENT").is_file():
        cur = json.loads((b / "CURRENT").read_bytes())
        c = json.loads((b / "commits" / cur["commit"].split(":")[1]).read_bytes())
        return b / "releases" / c["release"].split(":")[-1]
    return b


def corridor(ref: RefLine, U, key, ds=0.5, reach=25.0, w_min=2.5, w_max=30.0, s_lo=0.0, s_hi=None):
    """Edges by ray-casting the support union U along the reference-line normal (interval containing t = 0)."""
    s_hi = ref.length if s_hi is None else s_hi
    s = np.r_[np.arange(s_lo, s_hi, ds), s_hi]
    P, N = ref.xy(s), ref.normal(s)
    tl, tr, ok = np.full(len(s), np.nan), np.full(len(s), np.nan), np.zeros(len(s), bool)
    rays = shapely.linestrings(np.stack([P - reach * N, P + reach * N], axis=1))
    hits = shapely.intersection(rays, U)
    for i, h in enumerate(hits):
        iv = []
        for g in getattr(h, "geoms", [h]):
            if g.is_empty or g.geom_type != "LineString":
                continue
            t = (shapely.get_coordinates(g) - P[i]) @ N[i]
            iv.append([t.min(), t.max()])
        iv.sort()
        merged = []
        for a, b in iv:                        # pieces split at union vertices (e.g. a node ON the ray) are merged
            if merged and a <= merged[-1][1] + 0.001:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            if a <= 1e-6 and b >= -1e-6:
                tl[i], tr[i] = b, a
        w = tl[i] - tr[i]
        ok[i] = np.isfinite(w) and w_min <= w <= w_max and tl[i] < reach - 0.01 and tr[i] > -reach + 0.01
    if ok.any():
        med = np.median((tl - tr)[ok])
        ok &= np.abs((tl - tr) - med) <= 0.25 * med          # junction mouths / bays: no running section
    # running median over 10 m of valid stations: a lane boundary must not follow outline jitter / bay corners
    # (a real lane addition is a lane-table change, MARK-2); ESTIMATE window
    idx = np.flatnonzero(ok)
    if len(idx) > 3:
        h = int(round(5.0 / ds))
        tl_s, tr_s = tl.copy(), tr.copy()
        for j, i in enumerate(idx):
            win = idx[max(0, j - h):j + h + 1]
            win = win[np.abs(s[win] - s[i]) <= 5.0 + 1e-9]
            # conservative: smoothing may move an edge inward, never outward of the delivered outline
            tl_s[i], tr_s[i] = min(np.median(tl[win]), tl[i]), max(np.median(tr[win]), tr[i])
        tl, tr = tl_s, tr_s
    tl, tr = np.where(ok, tl, 0.0), np.where(ok, tr, 0.0)
    return G.Corridor(key, s, tl, tr, ok, [], "INFERRED (ray-cast to the delivered support outline)")


def drape_all(marks, surf: Surface, to_xy):
    for m in marks:
        for p in m["pieces"]:
            xy = to_xy(p["s"], p["t"])
            if p.get("closed"):
                xy = np.r_[xy, xy[:1]]
            runs, miss = surf.drape(xy)
            p["runs"] = runs
            p["unsupported_m"] = miss


def load_release(build):
    rel = find_release(build)
    name, dec = PF.find_features(rel)
    return rel, dec["features"], dec["frame_record"]


def tri_surface(feats, frame_record, fids):
    frame = LocalFrame.from_record(frame_record)
    V, T, F, off = [], [], [], 0
    for f in feats:
        if f["feature_id"] not in fids:
            continue
        v = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        t = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        V.append(v); T.append(t + off); F += [f["feature_id"]] * len(t); off += len(v)
    return Surface(np.concatenate(V), np.concatenate(T), np.array(F))


# ---------------------------------------------------------------------------------------------------------------------
def bergen(build, bru_key="703759791", ext_m=60.0, guide=False):
    from .. import sources_no as SN
    from ..refline.build import Datum
    T = {}
    t0 = time.perf_counter()
    rel, feats, frame_record = load_release(build)
    T["load_release_s"] = time.perf_counter() - t0
    region = json.loads((REPO / "compiler/real/regions/bergen_slice1.json").read_bytes())
    bbox = tuple(np.asarray(region["bbox_mm"], float) / 1000.0)
    inp = lambda k: SimpleNamespace(path=DATA / region["inputs"][k]["path"], name=k)
    bru = {b.key: b for b in SN.load_nvdb_objects(inp("nvdb_bru"), bbox)[0]}[bru_key]
    segs = [sg for sg in SN.load_nvdb_segments(inp("nvdb_vegnett"), bbox)[0]
            if sg.props["detaljniva"] != "Vegtrase" and not sg.props["z_sentinel"]]
    line3, chain = _bergen_chain(bru.line, segs, ext_m)
    datum = Datum(region, frame_record, tuple(np.r_[line3[:, :2].min(0) - 60, line3[:, :2].max(0) + 60]))
    enu = datum.enu(line3)
    ref = RefLine(enu[:, :2], tol_m=0.10)
    key = f"no.nvdb.bru:{bru_key}#refline"
    fids = {f["feature_id"] for f in feats if dict(f["attributes"]).get("refline_site") == f"bru{bru_key}"
            and dict(f["attributes"]).get("refline_kind") in ("approach", "deck")}
    surf = tri_surface(feats, frame_record, fids)
    U = surf.union()
    cor = corridor(ref, U, key)
    # lanes: NVDB feltoversikt of the segments on the deck (as sites.bergen_road), direction from geometry
    mid = shapely.line_interpolate_point(shapely.linestrings(bru.line[:, :2]), 0.5, normalized=True)
    on = [sg for sg in segs if shapely.linestrings(sg.line[:, :2]).buffer(1.0).contains(mid)]
    felt = sorted({f for sg in on for f in sg.props["felt"].split(",") if f}, key=lambda c: (len(c), c))
    sg = on[0]
    d_seg = datum.enu(sg.line[[0, -1]])[:, :2]
    s_a, _ = ref.st(d_seg)
    along = bool(s_a[1] > s_a[0])
    table = LN.from_nvdb(key, ",".join(felt), along)
    speed, sp_ev = _osm_speed(region, datum, ref)
    ctx = G.Ctx("NO", speed, structure="bridge")
    marks, rep = G.lines(table, cor, speed, sp_ev, ctx=ctx, guide_lines=guide)
    t1 = time.perf_counter()
    drape_all(marks, surf, lambda s, t: ref.point(np.asarray(s), np.asarray(t)))
    T["drape_s"] = time.perf_counter() - t1
    # reconstruction check: delivered top vertices re-projected on our reference line (t should hit node fractions)
    Vd = surf.P.reshape(-1, 3)
    sv, tv = ref.st(Vd[:, :2])
    ins = (sv > 1) & (sv < ref.length - 1)
    recon = {"centre_nodes_abs_t_p50_mm": round(float(np.percentile(np.min(np.abs(tv[ins, None] - np.array(
        [-1, -0.5, 0, 0.5, 1])[None, :] * float(np.median(cor.tl[cor.valid]))), axis=1), 50)) * 1000, 2)}
    refl = {key: np.c_[ref.xy(np.r_[np.arange(0, ref.length, 1.0), ref.length]),
                       np.zeros(len(np.r_[np.arange(0, ref.length, 1.0), ref.length]))]}
    meta = {"region": "bergen_slice1", "road_key": key, "chain": chain, "felt": felt, "link_along_s": along,
            "nvdb_type_veg": sorted({sg_.props.get("type_veg", "") for sg_ in on}),
            "speed_class": speed, "speed_evidence": sp_ev, "ref_length_m": round(ref.length, 3),
            "ref_plan_dev_mm": round(ref.max_dev_m * 1000, 1), "support_features": sorted(fids),
            "corridor_valid_permille": int(1000 * cor.valid.mean()), "reconstruction": recon,
            "width_p50_mm": int(1000 * float(np.median((cor.tl - cor.tr)[cor.valid]))), "roles": rep["roles"],
            "boundary_states": {key: rep["boundary_states"]}, "warnings": rep["warnings"], "paved_mm": rep["paved_mm"]}
    return rel, feats, frame_record, marks, [table.to_record()], [], refl, surf, meta, T


def _bergen_chain(core, segs, ext_m):
    """Same chain rule as refline/sites.bergen_road.extend (copied: that function is not importable on its own)."""
    from shapely import ops
    chain = ["bru"]

    def extend(cur, side):
        out, ext = cur, 0.0
        while ext < ext_m:
            end, prev = (out[-1], out[-2]) if side > 0 else (out[0], out[1])
            d0 = (end[:2] - prev[:2]) / max(np.hypot(*(end[:2] - prev[:2])), 1e-9)
            best = None
            for sg in segs:
                L = shapely.linestrings(sg.line)
                if L.distance(shapely.points(end[:2])) > 1.5:
                    continue
                pos = L.project(shapely.points(end[:2]))
                for a, b in ((pos, L.length), (pos, 0.0)):
                    if abs(b - a) < 3.0:
                        continue
                    c = np.asarray(ops.substring(L, a, b).coords)
                    if c.shape[1] < 3:
                        continue
                    dd = c[min(2, len(c) - 1), :2] - c[0, :2]
                    dd = dd / max(np.hypot(*dd), 1e-9)
                    ang = np.degrees(np.arccos(np.clip(dd @ d0, -1, 1)))
                    if ang < 35 and (best is None or ang < best[0]):
                        best = (ang, sg.key, c)
            if best is None:
                break
            _, k, c = best
            Lc = shapely.linestrings(c)
            if Lc.length > ext_m - ext + 1.0:
                c = np.asarray(ops.substring(Lc, 0.0, ext_m - ext + 1.0).coords)
            chain.append(("+" if side > 0 else "-") + k)
            ext += float(np.hypot(*np.diff(c[:, :2], axis=0).T).sum())
            out = np.vstack([out, c[1:]]) if side > 0 else np.vstack([c[::-1][:-1], out])
        return out
    return extend(extend(core, +1), -1), chain


def _osm_speed(region, datum, ref):
    """Speed class from the maxspeed of OSM ways overlapping the reference line (ODbL, community-observed)."""
    osm = json.loads((DATA / region["inputs"]["osm"]["path"]).read_bytes())
    best = None
    mid = shapely.points(ref.xy(np.array([0.5 * ref.length]))[0])
    for e in osm["elements"]:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("highway") not in VEHICLE or "maxspeed" not in t:
            continue
        xy = _ll_to_enu(datum.frame, [(g["lon"], g["lat"]) for g in e["geometry"]])
        d = shapely.linestrings(xy).distance(mid)
        if d < 5 and (best is None or d < best[0]):
            best = (d, t["maxspeed"])
    if best is None:
        return "le50", "PROCEDURAL (no OSM maxspeed: default le50)"
    v = int(best[1].split()[0]) if best[1].split()[0].isdigit() else 50
    return ("le50" if v <= 50 else "60_80" if v <= 80 else "ge90"), f"OBSERVED (OSM maxspeed={best[1]})"


def _ll_to_enu(frame, lonlat, h=45.0):
    ll = np.asarray(lonlat, float)
    q = quantize_ecef(geodetic_to_ecef(ll[:, 1], ll[:, 0], np.full(len(ll), h)))
    return frame.ecef_q_to_local(q)[:, :2]


# ---------------------------------------------------------------------------------------------------------------------
def rotterdam(build, way_id=None, guide=False):
    T = {}
    t0 = time.perf_counter()
    rel, feats, frame_record = load_release(build)
    T["load_release_s"] = time.perf_counter() - t0
    frame = LocalFrame.from_record(frame_record)
    region = json.loads((REPO / "compiler/real/regions/rotterdam_slice1.json").read_bytes())
    osm_path = region["inputs"].get("osm", {}).get("path", "raw/osm/rotterdam_slice1/overpass.json")
    osm = json.loads((DATA / osm_path).read_bytes())
    ways = {e["id"]: e for e in osm["elements"] if e["type"] == "way" and e.get("tags", {}).get("highway") in VEHICLE}
    carr = [f for f in feats if f["class"] == "road" and dict(f["attributes"]).get("src_functie") == "rijbaan lokale weg"
            and str(dict(f["attributes"]).get("bgt_level", "0")) == "0"]
    allsurf = tri_surface(carr, frame_record, {f["feature_id"] for f in carr})
    Uall = allsurf.union()
    node_use = {}
    for w in ways.values():
        for n in w["nodes"]:
            node_use.setdefault(n, set()).add(w["id"])
    cand = []
    for w in ways.values():
        t = w["tags"]
        if way_id is not None and w["id"] != way_id:
            continue
        if t.get("highway") not in ("secondary", "tertiary", "primary") or not LN._count(t.get("lanes")):
            continue
        xy = _ll_to_enu(frame, [(g["lon"], g["lat"]) for g in w["geometry"]], 45.0)
        L = shapely.linestrings(xy)
        inside = shapely.intersection(L, Uall).length / max(L.length, 1e-9)
        ms_ = t.get("maxspeed", "")
        fast = not (ms_.isdigit() and int(ms_) <= 30)
        cand.append((("turn:lanes" in t or "turn:lanes:forward" in t) * 1, inside > 0.8, L.length, w["id"], xy, fast))
    cand.sort(key=lambda c: (c[1], c[5], c[0], c[2], -c[3]), reverse=True)
    if not cand:
        raise SystemExit("no candidate way")
    _, _, _, wid, xy, _ = cand[0]
    w = ways[wid]
    key = f"org.osm.way:{wid}"
    ref = RefLine(xy, tol_m=0.10)
    L = shapely.linestrings(xy)
    fids = {f for f, poly in zip(allsurf.fid, allsurf.polys) if shapely.distance(poly, L) < 20.0}
    surf = tri_surface(carr, frame_record, fids)
    U = surf.union()
    cor = corridor(ref, U, key)
    zones = []
    for i, n in enumerate(w["nodes"]):
        # service ways (driveways, yards) do not create conflict zones (ESTIMATE: lines continue across driveways)
        others = {o for o in node_use.get(n, set()) - {wid} if ways[o]["tags"].get("highway") != "service"}
        if not others:
            continue
        s_n = float(ref.st(xy[i:i + 1])[0][0])
        half = max(LN._count(ways[o]["tags"].get("lanes")) or 2 for o in others) * 3.0 / 2 + 2.0   # ESTIMATE
        a, b = max(0.0, s_n - half), min(ref.length, s_n + half)
        zid = "jz-" + canon.hex_of(canon.digest_obj({"node": int(n)}))[:12]
        zones.append({"zone_id": zid, "road_key": key, "osm_node": int(n), "s0_mm": int(a * 1000), "s1_mm": int(b * 1000),
                      "rule": "OSM shared node; radius = max crossing lanes x 3.0 m / 2 + 2 m (ESTIMATE)",
                      "crossing_ways": sorted(int(o) for o in others)})
        cor.zones.append((a, b, zid))
    table, notes = LN.from_osm(key, w["tags"], True, "NL")
    ms = w["tags"].get("maxspeed", "")
    speed = "le50" if (not ms.isdigit() or int(ms) <= 50) else ("60_80" if int(ms) <= 80 else "ge90")
    sp_ev = f"OBSERVED (OSM maxspeed={ms})" if ms else "PROCEDURAL (no maxspeed)"
    marks = []
    rep = {"roles": {}, "boundary_states": {}, "warnings": [], "paved_mm": None}
    etw30 = ms.isdigit() and int(ms) <= 30 and w["tags"].get("lane_markings") != "yes"
    if etw30:
        notes.append("maxspeed <= 30: EHK erftoegangsweg has no centre line (SECONDARY): no longitudinal lines")
    if table is not None and not etw30:
        # MARK-2: category-dependent (NO blanket 'no edge lines'). OSM primary/secondary at <= 50 km/h inside the BGT
        # built-up carriageway = gebiedsontsluitingsweg, built-up (DEDUCED from highway class + maxspeed, not sourced);
        # lane/edge values for that cell are UNKNOWN in the registry -> only the one-road MEASURED fallback applies.
        ctx = G.Ctx("NL", speed, speed_kmh=int(ms) if ms.isdigit() else None,
                    road_category="gebiedsontsluitingsweg", built_up=True, nl_mode="measured_one_road")
        marks, rep = G.lines(table, cor, speed, sp_ev, ctx=ctx, guide_lines=guide)
        marks += G.arrows(table, cor, "high", ctx.speed_kmh) + G.arrows(table, cor, "low", ctx.speed_kmh)
    t1 = time.perf_counter()
    drape_all(marks, surf, lambda s, t: ref.point(np.asarray(s), np.asarray(t)))
    T["drape_s"] = time.perf_counter() - t1
    sr = np.r_[np.arange(0, ref.length, 1.0), ref.length]
    refl = {key: np.c_[ref.xy(sr), np.zeros(len(sr))]}
    meta = {"region": "rotterdam_slice1", "road_key": key, "osm_tags": w["tags"], "lane_notes": notes,
            "speed_class": speed, "speed_evidence": sp_ev, "ref_length_m": round(ref.length, 3),
            "ref_plan_dev_mm": round(ref.max_dev_m * 1000, 1), "support_features": sorted(fids),
            "corridor_valid_permille": int(1000 * cor.valid.mean()),
            "width_p50_mm": int(1000 * float(np.median((cor.tl - cor.tr)[cor.valid]))) if cor.valid.any() else 0,
            "roles": rep["roles"], "boundary_states": {key: rep["boundary_states"]}, "warnings": rep["warnings"],
            "paved_mm": rep["paved_mm"], "candidates": [[c[3], round(c[2], 1), bool(c[1]), c[0]] for c in cand[:8]]}
    return rel, feats, frame_record, marks, [table.to_record()] if table else [], zones, refl, surf, meta, T


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("site", choices=["bergen", "rotterdam"])
    ap.add_argument("--release", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--way", type=int)
    ap.add_argument("--guide", action="store_true", help="also emit separate junction_guide_line features")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    if a.site == "bergen":
        res = bergen(a.release, guide=a.guide)
    else:
        res = rotterdam(a.release, a.way, a.guide)
    rel, feats, frame_record, marks, tables, zones, refl, surf, meta, T = res
    rep = {"meta": meta, "support_steps_mm": [[int(round(x * 1000)), int(round(y * 1000)), int(round(dz * 1000))]
                                              for x, y, dz in surf.steps],
           "unsupported_mm": int(round(1000 * sum(p.get("unsupported_m", 0) for m in marks for p in m["pieces"])))}
    rep["meta"] = json.loads(json.dumps(meta, default=str))
    rep["meta"]["roles"] = {str(k): v for k, v in meta["roles"].items()}
    rep["boundary_states"] = {rk: {str(k): v for k, v in st.items()} for rk, st in meta["boundary_states"].items()}
    rep["meta"].pop("boundary_states", None)
    inputs = {"release": rel.name, "features_file": "features.arrow"}
    t1 = time.perf_counter()
    data = PR.encode(marks, frame_record, tables, zones, inputs, _intify(rep), refl)
    T["encode_s"] = time.perf_counter() - t1
    t2 = time.perf_counter()
    doc = PR.decode(data)
    chk = CK.run(doc, feats)
    T["check_s"] = time.perf_counter() - t2
    T["total_s"] = time.perf_counter() - t0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "markings.json").write_bytes(data)
    summary = {"site": a.site, "markings": len(marks),
               "by_type": {k: sum(1 for m in marks if m["type"] == k) for k in sorted({m["type"] for m in marks})},
               "pieces": sum(len(m["pieces"]) for m in marks),
               "painted_length_m": round(sum((p["s1_mm"] - p["s0_mm"]) for m in marks for p in m["pieces"]
                                             if m["geometry_kind"] == "line") / 1000, 1),
               "bytes": len(data), "sha256": canon.digest_bytes(data), "timing_s": {k: round(v, 3) for k, v in T.items()},
               "check": chk, "meta": rep["meta"], "support_steps": len(surf.steps),
               "unsupported_mm": rep["unsupported_mm"]}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({k: summary[k] for k in ("site", "markings", "by_type", "pieces", "painted_length_m", "bytes",
                                              "timing_s", "support_steps", "unsupported_mm")}, default=str))
    print("check", chk["status"], {k: (v["checked"], v["fail"]) for k, v in chk.items() if isinstance(v, dict)
                                   and "fail" in v})
    return 0 if chk["status"] == "OK" else 1


def _intify(o):
    if isinstance(o, float):
        return int(round(o))
    if isinstance(o, dict):
        return {str(k): _intify(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_intify(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


if __name__ == "__main__":
    sys.exit(main())
