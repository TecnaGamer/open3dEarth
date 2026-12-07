"""INT-3: road markings as a RELEASE product (compiler/real/DESIGN_INT3.md). Called by pipeline_real AFTER the exact
ownership gate on the decoded, delivered features of the same compile; returns markings.json bytes (o3e.markings v2).

One code path for every road key of a region (the MARK-1/MARK-2 prototypes handled one road each):
  NO (Bergen)    road key = NVDB vegnett segment with feltoversikt; support = delivered features identified with the
                 segment (its own road feature, NVDB Bru / Tunnelløp features whose linear reference overlaps it, REF-2
                 approach/deck features whose chain contains it). Junction zones at segment nodes of degree >= 3.
  NL (Rotterdam) road key = OSM way with a lanes tag (derived input, ODbL); support = delivered BGT rijbaan road
                 features on the way's level within 20 m (DEDUCED association, recorded per marking); corridor cut at
                 the midline to any other same-level vehicle way. Junction zones at shared OSM nodes (MARK-1 rule).
Pure function of (region options, declared input bytes, delivered features, scene report): no clock, no randomness,
sorted iteration, integer-mm product -> byte-identical on a repeat compile."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely

from ... import canon
from ...coordinates import LocalFrame
from ..refline.core import RefLine
from .. import code_closure as CC
from . import blas
from . import conventions as C
from . import generate as G
from . import lanes as LN
from . import product as PR
from .proto import VEHICLE, _ll_to_enu, drape_all, tri_surface

RELEASE_VERSION = "o3e-markings-release@1"
NO_TYPES = {"Enkel bilveg", "Kanalisert veg", "Rampe", "Sykkelveg"}
NL_SURFACE_FUNCTIONS = ("rijbaan",)           # BGT wegdeel functie prefix of a carriageway
DEFAULTS = {"guide_lines": False, "nl_category": "sourced_only", "nl_mode": "crow", "support_radius_mm": 20000,
            "zone_lane_mm": 3000, "zone_margin_mm": 2000}
VALUE_FIELDS = ("width", "pattern", "colour", "edge_offset", "length")


def code_digest() -> str:
    """Import closure of the markings package inside `compiler` (generator, drape, conventions, product, checker, this
    adapter, refline core AND every shared module they use: geodesy, coordinates, source loaders, ...; INT-3b F6) +
    the conventions registry content: a change to any of them re-keys the markings action and makes a release STALE."""
    return canon.digest_obj({"version": RELEASE_VERSION,
                             "closure": CC.closure_digest(sorted(Path(__file__).resolve().parent.glob("*.py"))),
                             "conventions": C.digest()})


def options(region: dict):
    o = (region.get("derived_products") or {}).get("markings")
    if not o:
        return None
    if not isinstance(o, dict) or o.get("enabled") is not True:
        raise ValueError("derived_products.markings must be an object with enabled: true")
    unknown = set(o) - set(DEFAULTS) - {"enabled", "inputs"}
    if unknown:
        raise ValueError(f"derived_products.markings: unknown options {sorted(unknown)}")
    out = dict(DEFAULTS)
    out.update({k: v for k, v in o.items() if k not in ("enabled", "inputs")})
    if out["nl_category"] not in ("sourced_only", "osm_deduced") or out["nl_mode"] not in ("crow", "measured_one_road"):
        raise ValueError(f"derived_products.markings: bad nl_category / nl_mode {out}")
    return out


def enabled(region: dict) -> bool:
    return options(region) is not None


def input_specs(region: dict) -> dict:
    """name -> spec of every input the markings product reads: derived-only inputs declared under
    derived_products.markings.inputs plus the scene inputs it re-reads (by profile)."""
    o = (region.get("derived_products") or {}).get("markings") or {}
    specs = {}
    if region.get("profile", "nl") == "no":
        for n in ("nvdb_vegnett", "nvdb_bru", "nvdb_tunnellop", "osm"):
            if n in region["inputs"]:
                specs[n] = region["inputs"][n]
    for n, s in sorted((o.get("inputs") or {}).items()):
        if n in specs or n in region["inputs"]:
            raise ValueError(f"derived input {n} collides with a scene input name")
        specs[n] = s
    return specs


# ---------------------------------------------------------------------------------------------------------------------
FOLD_LIMIT = 0.5          # |t| x |curvature| above which an offset line folds / cusps (ESTIMATE: 0.5 keeps r_offset >= r/2)
SUPPORT_INSET_M = 0.05    # boundary sample points must lie this far inside the delivered support union (ESTIMATE)


def corridor(ref: RefLine, U, key, others=None, ds=0.5, reach=25.0, w_min=2.5, w_max=30.0, fracs=None,
             edge_inset_m=0.10):
    """MARK-1 corridor (ray-cast to the delivered support union, edges never outward of it) + INT-3 midline cut: a
    ray that meets another same-level vehicle way at signed offset t_o caps that side at t_o / 2 (two OSM ways on one
    carriageway never both paint across the whole width)."""
    s = np.r_[np.arange(0.0, ref.length, ds), ref.length]
    P, N = ref.xy(s), ref.normal(s)
    rays = shapely.linestrings(np.stack([P - reach * N, P + reach * N], axis=1))
    hits = shapely.intersection(rays, U)
    cap_l, cap_r = np.full(len(s), np.inf), np.full(len(s), -np.inf)
    if others is not None and not others.is_empty:
        for i, h in enumerate(shapely.intersection(rays, others)):
            if h.is_empty:
                continue
            t = (shapely.get_coordinates(h) - P[i]) @ N[i]
            tp, tn = t[t > 0.05], t[t < -0.05]
            if len(tp):
                cap_l[i] = tp.min() / 2.0
            if len(tn):
                cap_r[i] = tn.max() / 2.0
    # self-cut: a ray meeting ANOTHER part of the same reference line (hairpin, loop: both legs on one delivered
    # polygon) caps that side at half the distance, like a foreign way
    sh = shapely.intersection(rays, ref.source)
    pts, idx = shapely.get_coordinates(sh, return_index=True)
    if len(pts):
        tt = np.einsum("ij,ij->i", pts - P[idx], N[idx])
        cand = np.abs(tt) > 0.05                       # the station itself (t = 0) is never a self-hit
        pts, idx, tt = pts[cand], idx[cand], tt[cand]
        if len(pts):
            sv = ref.st(pts)[0]                        # one batched locate for all candidate hits
            far = np.abs(sv - s[idx]) > np.maximum(2.0 * np.abs(tt), 1.0)
            for i, t in zip(idx[far], tt[far]):
                if t > 0:
                    cap_l[i] = min(cap_l[i], t / 2.0)
                else:
                    cap_r[i] = max(cap_r[i], t / 2.0)
    tl, tr, ok = np.full(len(s), np.nan), np.full(len(s), np.nan), np.zeros(len(s), bool)
    for i, h in enumerate(hits):
        iv = []
        for g in getattr(h, "geoms", [h]):
            if g.is_empty or g.geom_type != "LineString":
                continue
            t = (shapely.get_coordinates(g) - P[i]) @ N[i]
            iv.append([t.min(), t.max()])
        iv.sort()
        merged = []
        for a, b in iv:
            if merged and a <= merged[-1][1] + 0.001:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            if a <= 1e-6 and b >= -1e-6:
                tl[i], tr[i] = min(b, cap_l[i]), max(a, cap_r[i])
        w = tl[i] - tr[i]
        ok[i] = np.isfinite(w) and w_min <= w <= w_max and tl[i] < reach - 0.01 and tr[i] > -reach + 0.01
    if ok.any():
        med = np.median((tl - tr)[ok])
        ok &= np.abs((tl - tr) - med) <= 0.25 * med
    idx = np.flatnonzero(ok)
    if len(idx) > 3:
        h = int(round(5.0 / ds))
        tl_s, tr_s = tl.copy(), tr.copy()
        for j, i in enumerate(idx):
            win = idx[max(0, j - h):j + h + 1]
            win = win[np.abs(s[win] - s[i]) <= 5.0 + 1e-9]
            tl_s[i], tr_s[i] = min(np.median(tl[win]), tl[i]), max(np.median(tr[win]), tr[i])
        tl, tr = tl_s, tr_s
    # INT-3 validity rules (generator side; the release validator judges the result independently):
    # (a) offset regularity: no boundary may sit where |t| x |kappa| >= FOLD_LIMIT (inner side of a tight curve: the
    #     offset line folds back, s would decrease along the marking);
    # (b) support continuity: every boundary sample at the station AND half-way to the next station lies inside the
    #     delivered support union eroded by SUPPORT_INSET_M (notches between stations break no line: it ends cleanly)
    if ok.any():
        kap = np.abs(ref.kappa(s))
        ok &= np.maximum(np.abs(tl), np.abs(tr)) * kap < FOLD_LIMIT
    if ok.any() and fracs is not None:
        Ui = shapely.buffer(U, -SUPPORT_INSET_M)
        shapely.prepare(Ui)
        sm = np.r_[0.5 * (s[1:] + s[:-1]), s[-1]]
        Pm, Nm = ref.xy(sm), ref.normal(sm)
        tlm, trm = np.r_[0.5 * (tl[1:] + tl[:-1]), tl[-1]], np.r_[0.5 * (tr[1:] + tr[:-1]), tr[-1]]
        okm = np.r_[ok[1:] & ok[:-1], ok[-1]]
        for f_ in fracs:
            for (PP, NN, a_, b_, msk) in ((P, N, tl, tr, ok), (Pm, Nm, tlm, trm, okm)):
                t_ = a_ - f_ * (a_ - b_)
                t_ = np.where(f_ <= 0.0, t_ - edge_inset_m, np.where(f_ >= 1.0, t_ + edge_inset_m, t_))
                xy = PP + t_[:, None] * NN
                inside = shapely.contains_xy(Ui, xy[:, 0], xy[:, 1])
                bad = msk & ~inside
                if PP is P:
                    ok &= ~bad
                else:                                  # a bad midpoint invalidates both neighbouring stations
                    ok &= ~bad
                    ok[1:] &= ~bad[:-1]
    tl, tr = np.where(ok, tl, 0.0), np.where(ok, tr, 0.0)
    return G.Corridor(key, s, tl, tr, ok, [], "INFERRED (ray-cast to the delivered support outline)")


JOINT_MARGIN_M = 0.02     # clearance of each route cell from the joint plane (covers the footprint corner; ESTIMATE)
JOINT_REACH_M = 25.0      # only stations this close to the joined end are judged (= corridor ray reach)
JOINT_COS = float(np.cos(np.radians(35)))     # "one segment continues the other": the refline chain rule


def route_joints(ends: dict) -> dict:
    """BRG-4 S4 (DESIGN_BRG4.md section 12). ends: segment key -> [start, end], each (node id, xy, unit heading
    OUT of the segment). Where two route segments share a node and one continues the other, the plane through the node
    normal to the bisector of the headings separates their paint cells. -> {key: [(end index, J, d outward)]}"""
    out = {}
    keys = sorted(ends)
    for n, a in enumerate(keys):
        for b in keys[n + 1:]:
            for i, (na, xa, oa) in enumerate(ends[a]):
                for j, (nb, xb, ob) in enumerate(ends[b]):
                    oa_, ob_ = np.asarray(oa, float), np.asarray(ob, float)
                    if na is None or na != nb or -(oa_ @ ob_) <= JOINT_COS:
                        continue
                    d = (oa_ - ob_) / np.linalg.norm(oa_ - ob_)
                    J = 0.5 * (np.asarray(xa, float) + np.asarray(xb, float))
                    out.setdefault(a, []).append((i, J, d))
                    out.setdefault(b, []).append((j, J, -d))
    return out


def cut_to_cell(ref: RefLine, cor, joints):
    """End the corridor where its cross-section reaches the joint plane (less JOINT_MARGIN_M). The exact end station
    is solved and inserted, so the paint gap does not depend on the station step. Only ever invalidates paint."""
    for end, J, d in joints:
        if not cor.valid.any():
            return
        sv, lv, rv = cor.s[cor.valid], cor.tl[cor.valid], cor.tr[cor.valid]

        def over(s):                                   # > 0: the cross-section at s leaves the cell
            s = np.atleast_1d(np.asarray(s, float))
            P, N = ref.xy(s), ref.normal(s)
            e = [((P + np.interp(s, sv, t)[:, None] * N - J) @ d) for t in (lv, rv)]
            return np.maximum(*e) + JOINT_MARGIN_M

        near = (cor.s <= JOINT_REACH_M) if end == 0 else (cor.s >= ref.length - JOINT_REACH_M)
        bad = near & (over(cor.s) > 0)
        new = []
        for i in range(len(cor.s) - 1):
            lo, hi = (i, i + 1) if end == 1 else (i + 1, i)          # lo inside the cell side, hi towards the joint
            if bad[hi] and not bad[lo] and cor.valid[i] and cor.valid[i + 1]:
                a, b = float(cor.s[lo]), float(cor.s[hi])
                for _ in range(30):
                    m = 0.5 * (a + b)
                    a, b = (m, b) if over(m)[0] <= 0 else (a, m)
                new.append((max(i, 0) + 1, a))
        tl_new = [float(np.interp(x, sv, lv)) for _, x in new]
        tr_new = [float(np.interp(x, sv, rv)) for _, x in new]
        cor.valid = cor.valid & ~bad
        cor.tl, cor.tr = np.where(cor.valid, cor.tl, 0.0), np.where(cor.valid, cor.tr, 0.0)
        if new:
            at = [k for k, _ in new]
            cor.s = np.insert(cor.s, at, [x for _, x in new])
            cor.tl, cor.tr = np.insert(cor.tl, at, tl_new), np.insert(cor.tr, at, tr_new)
            cor.valid = np.insert(cor.valid, at, True)


def _labels(ev: dict) -> dict:
    """value field -> sorted list of 'evidence/verified' label items (from the conventions registry records)."""
    out = {}
    for f in VALUE_FIELDS:
        if f in ev and ev[f]:
            out[f] = sorted(str(ev[f]).split("+"))
    return out


def _verified(status: dict) -> bool:
    return bool(status) and all(C.parse_label(it)[1] == C.VP for items in status.values() for it in items)


class _Acc:
    """Accumulates per-road results into one document."""

    def __init__(self):
        self.marks, self.tables, self.zones, self.refl, self.states, self.road_states = [], [], [], {}, {}, {}
        self.steps, self.unsupported_mm, self.warnings, self.regenerated = [], 0, [], 0

    def add(self, key, ref, table, zones, marks, rep, surf, feats_by_id, rule, origin_mm):
        for m in marks:
            st = _labels(m["evidence"])
            m["value_status"] = st
            m["values_verified"] = _verified(st)
            m["evidence_class"] = "observed" if m.get("provenance") == "observed" else "inferred"
            fids = sorted({str(f) for p in m["pieces"] for (_P, fl) in p.get("runs", []) for f in fl})
            m["surface_keys"] = [list(k) for k in sorted({tuple(k) for f in fids for k in feats_by_id[f]["external_keys"]})]
            m["attachment_rule"] = rule
            for p in m["pieces"]:
                self.unsupported_mm += int(round(1000 * p.get("unsupported_m", 0.0)))
        self.marks += marks
        if table is not None:
            self.tables.append(table.to_record())
        self.zones += zones
        # published t = 0 polyline for independent re-projection (ref_stations: curvature-adaptive steps)
        tmax = max([abs(float(v)) for m in marks for p in m["pieces"] for v in np.atleast_1d(p["t"])] or [1.0])
        sr = ref_stations(ref, tmax)
        self.refl[key] = np.c_[ref.xy(sr), np.zeros(len(sr))]
        if rep is not None:
            self.states[key] = {str(k): v for k, v in rep["boundary_states"].items()}
            self.warnings += [f"{key}: {w}" for w in rep.get("warnings", [])]
        self.steps += [[int(round(x * 1000)), int(round(y * 1000)), int(round(dz * 1000))] for x, y, dz in surf.steps] \
            if surf is not None else []


REF_ANGLE_ERR_M = 0.003   # max lateral re-projection error of the published reference polyline at the widest marking


def ref_stations(ref, tmax, s_max_step=1.0, s_min_step=0.02):
    """Stations of the published t = 0 polyline: step <= REF_ANGLE_ERR_M / (|kappa| x tmax) (half-chord normal-angle
    error x offset) and <= chord-sagitta bound, clipped to [2 cm, 1 m]: the checker's polyline re-projection then
    agrees with the authoring spline to a few mm at every marking offset."""
    g = np.r_[np.arange(0.0, ref.length, 0.25), ref.length]
    kg = np.abs(ref.kappa(g))                          # one vectorised curvature table, 0.25 m
    kw = np.maximum.reduce([kg, np.r_[kg[1:], kg[-1:]], np.r_[kg[2:], kg[-1:], kg[-1:]]])   # max over [s, s+0.5]
    out, s = [0.0], 0.0
    while s < ref.length:
        k = float(kw[min(int(s / 0.25), len(kw) - 1)])
        step = s_max_step if k < 1e-9 else min(s_max_step, 2 * REF_ANGLE_ERR_M / (k * max(tmax, 0.5)),
                                                 (8 * 0.001 / k) ** 0.5)
        s = min(ref.length, s + max(step, s_min_step))
        out.append(s)
    return np.asarray(out)


def surf_fids(marks):
    return sorted({str(f) for m in marks for p in m["pieces"] for (_P, fl) in p.get("runs", []) for f in fl})


def _bbox_m(region):
    b = region["bbox_mm"] if region.get("profile", "nl") == "no" else region["bbox_rd_mm"]
    return tuple(np.asarray(b, float) / 1000.0)


def _speed_class(v):
    return "le50" if v <= 50 else ("60_80" if v <= 80 else "ge90")


def _maxspeed(tag):
    t = str(tag or "").split()
    return int(t[0]) if t and t[0].isdigit() else None


# ---------------------------------------------------------------------------------------------------------------------
def _road(acc, key, ref, support, frame_record, feats_by_id, table, ctx, zones_iv, zone_recs, others, opt, rule,
          origin_mm, anchor, arrows=False, joints=()):
    surf = tri_surface(support, frame_record, {f["feature_id"] for f in support})
    U = surf.union()
    cor = corridor(ref, U, key, others, fracs=table.boundary_fracs())
    cor.origin_mm, cor.anchor = int(origin_mm), anchor
    cut_to_cell(ref, cor, joints)
    for (a, b, zid) in zones_iv:
        cor.zones.append((a, b, zid))
    to_xy = lambda s, t: ref.point(np.asarray(s), np.asarray(t))          # noqa: E731
    for attempt in range(4):
        # generator self-consistency: a line piece that cannot be draped as ONE run on its carrier (support notch
        # between corridor samples) invalidates the corridor +-0.5 m around the break and the road is regenerated;
        # breaks at declared support steps (z joints, plan gap < 1 cm) are legitimate and kept
        surf.steps = []
        marks, rep = G.lines(table, cor, ctx.speed_class, acc_speed_ev(ctx), ctx=ctx,
                             guide_lines=bool(opt["guide_lines"]))
        if arrows:
            marks += G.arrows(table, cor, "high", ctx.speed_kmh) + G.arrows(table, cor, "low", ctx.speed_kmh)
        drape_all(marks, surf, to_xy)
        brk = []
        for m in marks:
            for p in m["pieces"]:
                runs = p.get("runs", [])
                xy0 = to_xy(np.array([p["s"][0]]), np.array([p["t"][0]]))[0]
                xy1 = to_xy(np.array([p["s"][-1]]), np.array([p["t"][-1]]))[0]
                if not runs:
                    brk += [xy0, xy1]
                    continue
                if np.hypot(*(runs[0][0][0, :2] - xy0)) > 0.01:
                    brk.append(xy0)
                if np.hypot(*(runs[-1][0][-1, :2] - xy1)) > 0.01 and not p.get("closed"):
                    brk.append(xy1)
                for (r0, _f0), (r1, _f1) in zip(runs[:-1], runs[1:]):
                    if np.hypot(*(r1[0, :2] - r0[-1, :2])) > 0.01:
                        brk += [r0[-1, :2], r1[0, :2]]
        if not brk or attempt == 3:
            break
        sb = ref.st(np.asarray(brk))[0]
        for x in sb:
            cor.valid &= np.abs(cor.s - x) > 0.5
        acc.regenerated += 1
    for m in marks:                          # the carrying surface = every delivered feature of this road key
        m["support_features"] = sorted(f["feature_id"] for f in support)
    acc.add(key, ref, table, zone_recs, marks, rep, surf, feats_by_id, rule, origin_mm)
    valid = int(1000 * cor.valid.mean()) if len(cor.valid) else 0
    acc.road_states[key] = {"state": "marked" if marks else "none:no-valid-interval-or-convention",
                            "corridor_valid_permille": valid, "support_features": len(support),
                            "lane_table": table.source, "markings": len(marks)}


def acc_speed_ev(ctx):
    return getattr(ctx, "_speed_ev", "UNKNOWN")


def _ctx(country, speed_kmh, speed_ev, **kw):
    sc = _speed_class(speed_kmh) if speed_kmh is not None else "le50"
    c = G.Ctx(country, sc, speed_kmh=speed_kmh, **kw)
    c._speed_ev = speed_ev if speed_kmh is not None else "PROCEDURAL (no maxspeed: default le50)"
    return c


# ---------------------------------------------------------------------------------------------------------------- NO
def _no(region, opt, paths, feats, frame_record, report, acc):
    from .. import sources_no as SN
    from ..sources_no import refs_overlap
    from ..geodesy import converter_for_region
    frame = LocalFrame.from_record(frame_record)
    conv = converter_for_region(region)
    bbox = _bbox_m(region)
    inp = lambda n: SimpleNamespace(path=paths[n], name=n)          # noqa: E731
    segs = [s for s in SN.load_nvdb_segments(inp("nvdb_vegnett"), bbox)[0] if s.props["detaljniva"] != "Vegtrase"]
    raw = {o["referanse"]: o for o in json.loads(paths["nvdb_vegnett"].read_bytes())["objekter"]}
    brus = SN.load_nvdb_objects(inp("nvdb_bru"), bbox)[0] if "nvdb_bru" in paths else []
    tuns = SN.load_nvdb_objects(inp("nvdb_tunnellop"), bbox)[0] if "nvdb_tunnellop" in paths else []
    by_key = {}
    for f in feats:
        for sid, k in f["external_keys"]:
            by_key.setdefault((sid, k.split("#")[0]), []).append(f)
    feats_by_id = {f["feature_id"]: f for f in feats}
    # REF-2 accepted groups: segment -> refline approach/deck features of the group
    ref_sup, unit_routes = {}, []            # unit_routes: segment keys of each BRG-4 chain unit
    for g in (report.get("refline") or {}).get("groups", []):
        site = g.get("site")
        fs = [f for f in feats if dict(f["attributes"]).get("refline_site") == site
              and dict(f["attributes"]).get("refline_kind") in ("approach", "deck")]
        chain = [c[1:] for c in g.get("properties", {}).get("chain", []) if str(c)[:1] in "+-"]
        bru = [c.split(":")[1] for c in g.get("properties", {}).get("chain", []) if str(c).startswith("bru:")]
        bref = [b.refs for b in brus if b.key in bru]
        route = [sg.key for sg in segs if sg.key in chain or any(refs_overlap(sg.refs, r) for r in bref)]
        for k in route:
            ref_sup.setdefault(k, []).extend(fs)
        if "unit" in g.get("properties", {}):
            unit_routes.append(set(route))
    car = [s for s in segs if s.props["type_veg"] in NO_TYPES]
    # junction nodes: degree >= 3 among delivered car / cycle segments (raw start/end node ids)
    deg = {}
    for sg in car:
        r = raw[sg.key]
        for n in (r.get("startnode"), r.get("sluttnode")):
            deg.setdefault(n, []).append(sg)
    speed_tree, speed_val = _osm_speeds(paths.get("osm"), frame)
    prep, sup_of, enu_of = [], {}, {}
    for sg in sorted(car, key=lambda s: s.key):                  # pass 1: support identity + geometry per segment
        r = raw[sg.key]
        felt = r.get("feltoversiktMetreringsretning") or r.get("feltoversikt") or []
        key = f"no.nvdb.vegnett:{sg.key}"
        support = list(by_key.get(("no.nvdb.vegnett", sg.key), []))
        structure = None
        for b in brus:
            if refs_overlap(sg.refs, b.refs):
                support += [f for f in by_key.get(("no.nvdb.bru", b.key), []) if f["class"] == "bridge_structure"]
                structure = "bridge"
        for t in tuns:
            if refs_overlap(sg.refs, t.refs):
                support += [f for f in by_key.get(("no.nvdb.tunnellop", t.key), []) if f["class"] in
                            ("tunnel_road", "road")]
                structure = structure or "tunnel"
        support += ref_sup.get(sg.key, [])
        support = sorted({f["feature_id"]: f for f in support if f["class"] in
                          ("road", "footway", "bridge_structure", "tunnel_road")}.values(), key=lambda f: f["feature_id"])
        ln = np.asarray(sg.line, float)
        z = np.zeros(len(ln)) if sg.props["z_sentinel"] else ln[:, 2]
        enu = frame.ecef_q_to_local(conv.to_ecef_q(np.c_[ln[:, :2], z]))[:, :2]
        sup_of[sg.key] = {f["feature_id"] for f in support}
        enu_of[sg.key] = enu
        prep.append((sg, r, felt, key, support, structure, enu))
    joints = {}
    for route in unit_routes:
        ends = {}
        for sg, r, _felt, _key, _support, _structure, enu in prep:
            if sg.key in route and len(enu) >= 2 and shapely.linestrings(enu).length >= 3.0:
                ref = RefLine(enu, tol_m=0.10)
                s = np.array([0.0, ref.length])
                P, N = ref.xy(s), ref.normal(s)
                T = np.c_[N[:, 1], -N[:, 0]]
                ends[sg.key] = [(r.get("startnode"), P[0], -T[0]), (r.get("sluttnode"), P[1], T[1])]
        for k, v in route_joints(ends).items():
            joints.setdefault(k, []).extend(v)
    for sg, r, felt, key, support, structure, enu in prep:     # pass 2: markings
        if not felt:
            acc.road_states[key] = {"state": "none:no-lane-data (NVDB feltoversikt empty)", "markings": 0}
            continue
        if not support:
            acc.road_states[key] = {"state": "none:no-delivered-support (segment not built or fully replaced)",
                                    "markings": 0}
            continue
        if len(enu) < 2 or shapely.linestrings(enu).length < 3.0:
            acc.road_states[key] = {"state": "none:segment shorter than 3 m", "markings": 0}
            continue
        ref = RefLine(enu, tol_m=0.10)
        try:
            table = LN.from_nvdb(key, ",".join(felt), True)
        except ValueError as e:
            acc.road_states[key] = {"state": f"none:unparsed lane codes ({e})", "markings": 0}
            continue
        # NVDB linear reference: sequence length from segment lengde / position span (DEDUCED); s = 0 of this
        # segment sits at startposisjon x length on the veglenkesekvens -> dash phase continues across segments
        span = float(r["sluttposisjon"]) - float(r["startposisjon"])
        lseq = float(r.get("lengde") or 0.0) / span if span > 0 else 0.0
        origin = int(round(float(r["startposisjon"]) * lseq * 1000))
        zones_iv, zone_recs = [], []
        for end, n in ((0, r.get("startnode")), (1, r.get("sluttnode"))):
            others = [o for o in deg.get(n, []) if o.key != sg.key]
            if len(others) < 2:
                continue
            half = (max(len(raw[o.key].get("feltoversikt") or []) or 2 for o in others) * opt["zone_lane_mm"] / 2
                    + opt["zone_margin_mm"]) / 1000.0
            a, b = (0.0, min(half, ref.length)) if end == 0 else (max(0.0, ref.length - half), ref.length)
            zid = "jz-" + canon.hex_of(canon.digest_obj({"nvdb_node": str(n)}))[:12]
            zone_recs.append({"zone_id": zid, "road_key": key, "nvdb_node": str(n), "s0_mm": int(a * 1000),
                              "s1_mm": int(b * 1000), "crossing_segments": sorted(o.key for o in others),
                              "rule": "NVDB node of degree >= 3; radius = max crossing lanes x 3.0 m / 2 + 2 m (ESTIMATE)"})
            zones_iv.append((a, b, zid))
        v, ev = _speed_at(speed_tree, speed_val, ref)
        ctx = _ctx("NO", v, ev, structure=structure)
        sup_ids = {f["feature_id"] for f in support}
        shared = [enu_of[o] for o, ids in sorted(sup_of.items()) if o != sg.key and ids & sup_ids and o in enu_of]
        others = shapely.union_all([shapely.linestrings(e) for e in shared]) if shared else None
        _road(acc, key, ref, support, frame_record, feats_by_id, table, ctx, zones_iv, zone_recs, others, opt,
              "identity: NVDB segment / Bru / Tunnellop linear reference / REF-2 chain", origin,
              f"NVDB veglenkesekvens {sg.refs[0][0]} position 0 (startposisjon x lengde/span, DEDUCED)",
              joints=joints.get(sg.key, ()))


def _osm_speeds(path, frame):
    if path is None:
        return None, []
    osm = json.loads(Path(path).read_bytes())
    lines, vals = [], []
    for e in osm["elements"]:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("highway") not in VEHICLE or _maxspeed(t.get("maxspeed")) is None:
            continue
        xy = _ll_to_enu(frame, [(g["lon"], g["lat"]) for g in e["geometry"]])
        lines.append(shapely.linestrings(xy))
        vals.append((_maxspeed(t["maxspeed"]), t["maxspeed"], int(e["id"])))
    return (shapely.STRtree(lines) if lines else None), list(zip(lines, vals))


def _speed_at(tree, vals, ref):
    if tree is None:
        return None, "PROCEDURAL (no OSM input)"
    mid = shapely.points(ref.xy(np.array([0.5 * ref.length]))[0])
    best = None
    for i in tree.query(mid, predicate="dwithin", distance=5.0):
        line, (v, raw_tag, wid) = vals[int(i)]
        d = shapely.distance(line, mid)
        if best is None or (d, wid) < best[:2]:
            best = (d, wid, v, raw_tag)
    if best is None:
        return None, "PROCEDURAL (no OSM maxspeed within 5 m)"
    return best[2], f"OBSERVED (OSM way {best[1]} maxspeed={best[3]})"


# ---------------------------------------------------------------------------------------------------------------- NL
def _way_level(tags):
    try:
        lv = int(str(tags.get("layer", "0")).split(";")[0])
    except ValueError:
        lv = 0
    if tags.get("bridge") not in (None, "no") and lv <= 0:
        lv = 1
    if tags.get("tunnel") not in (None, "no") and lv >= 0:
        lv = -1
    return lv


def _nl_category(tags, opt):
    """(category, built_up, label). sourced_only: no NL source on disk names the EHK category (NWB wegtype empty)."""
    if opt["nl_category"] != "osm_deduced":
        return None, None, "UNKNOWN (no sourced NL road category; policy sourced_only)"
    v = _maxspeed(tags.get("maxspeed"))
    hw = tags.get("highway")
    if v is not None and v <= 30:
        return "erftoegangsweg_I", True, f"DEDUCED (OSM highway={hw} maxspeed={v})"
    if hw in ("primary", "secondary", "tertiary", "busway") and (v is None or v <= 50):
        return "gebiedsontsluitingsweg", True, f"DEDUCED (OSM highway={hw} maxspeed={v}; built-up from BGT urban slice)"
    return None, None, f"UNKNOWN (no category rule for highway={hw} maxspeed={v})"


def _nl(region, opt, paths, feats, frame_record, report, acc):
    frame = LocalFrame.from_record(frame_record)
    osm = json.loads(paths["osm_lanes"].read_bytes())
    ways = {e["id"]: e for e in osm["elements"] if e["type"] == "way" and e.get("tags", {}).get("highway") in VEHICLE}
    feats_by_id = {f["feature_id"]: f for f in feats}
    carr = []
    for f in feats:
        a = dict(f["attributes"])
        fn = str(a.get("src_functie", ""))
        if f["class"] == "road" and (fn.startswith(NL_SURFACE_FUNCTIONS) or fn == "OV-baan"):
            try:
                lv = int(a.get("bgt_level", 0))
            except (TypeError, ValueError):
                lv = 0
            carr.append((f, lv, fn))
    if not carr:
        return
    fpoly = []
    for f, lv, fn in carr:
        v = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        t = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        fpoly.append(shapely.union_all(shapely.polygons(v[t][:, :, :2]), grid_size=0.001) if len(t) else shapely.Polygon())
    tree = shapely.STRtree(fpoly)
    node_use = {}
    for w in ways.values():
        for n in w["nodes"]:
            node_use.setdefault(n, set()).add(w["id"])
    wxy = {wid: _ll_to_enu(frame, [(g["lon"], g["lat"]) for g in w["geometry"]], 45.0) for wid, w in ways.items()}
    wlv = {wid: _way_level(w["tags"]) for wid, w in ways.items()}
    rad = opt["support_radius_mm"] / 1000.0
    for wid in sorted(ways):
        w, t = ways[wid], ways[wid]["tags"]
        key = f"org.osm.way:{wid}"
        if not LN._count(t.get("lanes")):
            continue                                   # no lane count: not a marking road key (counted below)
        L = shapely.linestrings(wxy[wid])
        lv = wlv[wid]
        idx = tree.query(shapely.buffer(L, rad))
        support = []
        for i in sorted(int(x) for x in idx):
            f, flv, fn = carr[i]
            if (flv == 0 and lv == 0) or (flv >= 1 and lv >= 1) or (flv < 0 and lv < 0):
                if fn == "OV-baan" and t.get("highway") != "busway":
                    continue
                if shapely.distance(fpoly[i], L) < rad:
                    support.append(f)
        if not support:
            acc.road_states[key] = {"state": "none:no-delivered-carriageway on the way level", "markings": 0}
            continue
        table, notes = LN.from_osm(key, t, True, "NL")
        if table is None:
            acc.road_states[key] = {"state": "none:" + "; ".join(notes), "markings": 0}
            continue
        others = [shapely.linestrings(wxy[o]) for o in sorted(ways) if o != wid and wlv[o] == lv]
        others = shapely.union_all(others) if others else None
        ref = RefLine(wxy[wid], tol_m=0.10)
        zones_iv, zone_recs = [], []
        for i, n in enumerate(w["nodes"]):
            oth = {o for o in node_use.get(n, set()) - {wid} if ways[o]["tags"].get("highway") != "service"}
            if not oth:
                continue
            s_n = float(ref.st(wxy[wid][i:i + 1])[0][0])
            half = (max(LN._count(ways[o]["tags"].get("lanes")) or 2 for o in oth) * opt["zone_lane_mm"] / 2
                    + opt["zone_margin_mm"]) / 1000.0
            a, b = max(0.0, s_n - half), min(ref.length, s_n + half)
            zid = "jz-" + canon.hex_of(canon.digest_obj({"node": int(n)}))[:12]
            zone_recs.append({"zone_id": zid, "road_key": key, "osm_node": int(n), "s0_mm": int(a * 1000),
                              "s1_mm": int(b * 1000), "crossing_ways": sorted(int(o) for o in oth),
                              "rule": "OSM shared node; radius = max crossing lanes x 3.0 m / 2 + 2 m (ESTIMATE)"})
            zones_iv.append((a, b, zid))
        v = _maxspeed(t.get("maxspeed"))
        cat, built_up, cat_label = _nl_category(t, opt)
        ctx = _ctx("NL", v, f"OBSERVED (OSM maxspeed={t.get('maxspeed')})", road_category=cat, built_up=built_up,
                   nl_mode=opt["nl_mode"])
        n0 = len(acc.marks)
        _road(acc, key, ref, support, frame_record, feats_by_id, table, ctx, zones_iv, zone_recs, others, opt,
              f"spatial+level (DEDUCED): BGT rijbaan within {rad:g} m on OSM level {lv}; OSM and BGT share no ID",
              0, "OSM way first node (s = 0 of the full way geometry)", arrows=True)
        for m in acc.marks[n0:]:
            m["evidence"]["road_category"] = cat_label
        acc.road_states[key]["road_category"] = cat_label
        if notes:
            acc.road_states[key]["lane_notes"] = notes


# ---------------------------------------------------------------------------------------------------------------------
def build(region: dict, paths: dict, features: list, frame_record: dict, report: dict, features_digest: str,
          sources: list) -> bytes:
    """paths: input name -> Path (opened and verified by the caller); sources: their manifest-style records."""
    opt = options(region)
    acc = _Acc()
    with blas.pinned():                        # DET-1: the reference-line solves must not depend on the thread count
        if region.get("profile", "nl") == "no":
            _no(region, opt, paths, features, frame_record, report, acc)
        else:
            _nl(region, opt, paths, features, frame_record, report, acc)
        return encode_acc(acc, frame_record, features_digest, sources, opt)


def encode_acc(acc, frame_record, features_digest, sources, opt) -> bytes:
    states = acc.road_states
    by_type = {}
    for m in acc.marks:
        by_type[m["type"]] = by_type.get(m["type"], 0) + 1
    rep = {"support_steps_mm": acc.steps, "unsupported_mm": acc.unsupported_mm, "boundary_states": acc.states,
           "regenerations_after_support_breaks": acc.regenerated,
           "warnings": sorted(set(acc.warnings)), "counts": {"markings": len(acc.marks), "by_type": by_type,
                                                              "road_keys": len(states),
                                                              "road_keys_marked": sum(1 for s in states.values()
                                                                                      if s.get("markings"))}}
    licences = sorted({s["licence_id"] for s in sources})
    extra = {"sources": sources, "road_states": _intify(states),
             "value_policy": {"rule": "a value is VERIFIED only when every conventions-registry record it uses is "
                                      "VERIFIED-PRIMARY; REPORTED-UNVERIFIED / MEASURED-ONE-ROAD / ESTIMATE values keep "
                                      "that flag in evidence + value_status; UNKNOWN values emit nothing; no value of a "
                                      "non-observed marking is OBSERVED (M3-R-05)",
                              "options": opt, "registry_flags": {k: len(v) for k, v in
                                                                 sorted(C.unverified_report().items())}},
             "terms": {"licences": licences, "share_alike": "ODbL-1.0" in licences},
             "release_version": RELEASE_VERSION}
    return PR.encode(acc.marks, frame_record, acc.tables, acc.zones,
                     {"features.arrow": features_digest, "frame": canon.digest_obj(frame_record)},
                     _intify(rep), acc.refl, schema_version=PR.RELEASE_SCHEMA_VERSION, extra=extra)


def _intify(o):
    if isinstance(o, float):
        return int(round(o))
    if isinstance(o, dict):
        return {str(k): _intify(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_intify(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def sha256_path(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()
