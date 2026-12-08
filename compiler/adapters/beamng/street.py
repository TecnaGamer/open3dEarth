"""DEMO-9 street details, opt-in `--street <street_details.json>` (DESIGN.md section 14). Owner of: tram rails,
overhead contact wires, cantilever arms, and the pollarded-tree style. Visual only: collision is never touched here
(invariant I1; rails can therefore never create a bump).

Positions come from open vector data declared in the spec file (each source sha256-checked, parsed as JSON only):
  - BGT `spoor` lines (track centrelines; current objects only: `eind_registratie` empty, `relatieve_hoogteligging` 0,
    `functie` tram/sneltram). RD New -> level ENU through the release's own forward path (ortho.release_forward, I7).
  - OSM tram ways: gauge and electrification tags only (no geometry is taken from OSM).
  - Release streetlight instances (already drawn, with their released collision proxy) as candidate wire masts.
  - Pollarded trees: a PHOTO OBSERVATION (RD positions + image ids) matched to released tree instances.
Shapes (rail profile widths, wire height, arm and dropper shapes, the pollard framework) are INVENTED or ESTIMATES
and are labelled so in build_report.json and the package README.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from . import check as CK
from . import spec as SP
from . import trees as TR
from .ortho import release_forward
from .route import resample

STYLE_VERSION = "o3e-street@1"
SPEC_KIND = "o3e-street-details@1"
TRAM_FUNCTIONS = ("tram", "sneltram")
GAUGE_DEFAULT_M = 1.435            # used only if the OSM file states it (checked); else the build refuses rails
HEAD_W_M = 0.055                   # ESTIMATE: grooved tram rail head (running surface) width
GROOVE_W_M = 0.040                 # ESTIMATE: flange groove width
LIP_W_M = 0.015                    # ESTIMATE: guard lip width
RAIL_LIFT_M = 0.025                # visual lift above the delivered collision (markings: 0.02; rails cut through paint)
RAIL_STEP_M = 0.5                  # rail sampling along the track
RAIL_MAX_DZ_M = 0.2                # a rail segment is not drawn across a larger floor jump (deck edge, wall)
CORRIDOR_M = 70.0                  # rails/wires are drawn within this distance of the route lane
WIRE_H_M = 5.9                     # ESTIMATE: contact wire height above the rails
WIRE_R_M = 0.01                    # drawn radius (real contact wire ~6 mm; thicker so it does not vanish at distance)
WIRE_STEP_M = 2.0
WIRE_SMOOTH = 9                    # box filter over rail samples (4.5 m) for the wire height
ARM_MIN_M, ARM_MAX_M = 1.4, 4.5    # a streetlight this far from a wired track carries an arm (HYPOTHESIS)
ARM_FAR_M = 4.0                    # an arm continues to a parallel track at most this much further out
ARM_R_M = 0.045
ARM_ABOVE_WIRE_M = 0.35
MAST_CLASSES = ("streetlight",)
COLOURS = {"o3e_v_street_rail": ((0.46, 0.44, 0.42), 0.3, 0.9),       # polished head (linear colour, rough, metal)
           "o3e_v_street_groove": ((0.025, 0.024, 0.022), 0.9, 0.0),
           "o3e_v_street_wire": ((0.06, 0.05, 0.045), 0.5, 0.6),
           "o3e_v_street_steel": ((0.30, 0.31, 0.32), 0.5, 0.8)}                # arms + droppers


class StreetError(ValueError):
    pass


# ---- spec + sources --------------------------------------------------------------------------------------------------
def load_spec(path) -> dict:
    """Read the spec; every declared source must exist and match its sha256 (fail closed). Returns the spec with
    `_data` = {source name: parsed JSON} and `_digest` = sha256 of the spec bytes."""
    p = Path(path)
    raw = SP.read_bytes(p)
    doc = SP.parse(raw, p.name)
    if doc.get("kind") != SPEC_KIND:
        raise StreetError(f"{p.name}: kind {doc.get('kind')!r}, want {SPEC_KIND}")
    data = {}
    for name, src in sorted(doc.get("sources", {}).items()):
        f = Path(src["path"])
        f = f if f.is_absolute() else p.parent / f
        if not f.is_file():
            raise StreetError(f"source {name}: {f.name} missing")
        b = SP.read_bytes(f, SP.MAX_SOURCE_BYTES)
        if hashlib.sha256(b).hexdigest() != src.get("sha256"):
            raise StreetError(f"source {name}: sha256 mismatch")
        data[name] = SP.parse(b, f"source {name}")
    doc["_data"] = data
    doc["_digest"] = hashlib.sha256(raw).hexdigest()
    return doc


def tram_lines(geojson) -> list:
    """Current at-grade tram track centrelines from a BGT `spoor` GeoJSON (RD New) -> [(lokaal_id, (n,2) RD)] sorted."""
    out = []
    for f in geojson.get("features", []):
        pr = f.get("properties", {})
        if pr.get("eind_registratie") is not None or pr.get("functie") not in TRAM_FUNCTIONS:
            continue
        if int(pr.get("relatieve_hoogteligging") or 0) != 0:
            continue
        g = f.get("geometry") or {}
        parts = [g["coordinates"]] if g.get("type") == "LineString" else (
            g["coordinates"] if g.get("type") == "MultiLineString" else [])
        for k, c in enumerate(parts):
            a = np.asarray(c, np.float64)[:, :2]
            if len(a) >= 2:
                out.append((f"{pr.get('lokaal_id')}#{k}", a))
    out.sort(key=lambda t: (t[0], t[1].tobytes()))
    return out


def osm_tram_tags(osm) -> dict:
    ways = [e.get("tags", {}) for e in osm.get("elements", []) if e.get("type") == "way"
            and e.get("tags", {}).get("railway") == "tram"]
    return {"ways": len(ways), "gauges": sorted({t.get("gauge", "") for t in ways}),
            "electrified": sorted({t.get("electrified", "") for t in ways})}


# ---- geometry helpers ------------------------------------------------------------------------------------------------
def resample2(P, step):
    """Polyline (n,2) -> points every `step` m of arc length (ends kept)."""
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] < 1e-6:
        return P[:1].copy()
    n = max(2, int(np.ceil(s[-1] / step)) + 1)
    ss = np.linspace(0.0, s[-1], n)
    return np.stack([np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])], axis=1)


def left_normals(C):
    d = np.diff(C, axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-12)
    t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
    t = t / np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
    return np.stack([-t[:, 1], t[:, 0]], axis=1), t


def nearest(pts, ref, chunk=4096):
    """For each pts (n,2): (distance, index) of the nearest ref (m,2) point (brute force in chunks)."""
    d = np.empty(len(pts))
    idx = np.empty(len(pts), np.int64)
    for i in range(0, len(pts), chunk):
        q = pts[i:i + chunk]
        dd = ((q[:, None, :] - ref[None, :, :]) ** 2).sum(axis=2)
        k = dd.argmin(axis=1)
        idx[i:i + chunk] = k
        d[i:i + chunk] = np.sqrt(dd[np.arange(len(q)), k])
    return d, idx


def strip(C, n, z, o1, o2, valid):
    """Flat ribbon between lateral offsets o1, o2 (along left normal n) at heights z; segments where valid[i]."""
    lo, hi = min(o1, o2), max(o1, o2)
    m = len(C)
    L = np.column_stack([C + n * hi, z])
    R = np.column_stack([C + n * lo, z])
    P = np.concatenate([L, R])
    i = np.nonzero(valid)[0]
    T = np.concatenate([np.stack([i, m + i, i + 1], 1), np.stack([m + i, m + i + 1, i + 1], 1)])   # CCW from +Z
    return P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1))


def polytube(P, r, sides=4):
    """Tube along a near-horizontal polyline (m,3): rings in the (horizontal left normal, up) plane, outward normals,
    CCW seen from outside (same convention as trees._tube)."""
    d = np.diff(P, axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-12)
    t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
    t[:, 2] = 0.0
    t = t / np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
    e1 = np.stack([-t[:, 1], t[:, 0], np.zeros(len(t))], axis=1)
    e2 = np.tile([0.0, 0.0, 1.0], (len(t), 1))
    ang = 2 * np.pi * np.arange(sides) / sides
    ring = np.cos(ang)[None, :, None] * e1[:, None, :] + np.sin(ang)[None, :, None] * e2[:, None, :]  # (m,S,3)
    V = (P[:, None, :] + r * ring).reshape(-1, 3)
    N = ring.reshape(-1, 3)
    m = len(P)
    i = np.repeat(np.arange(m - 1), sides) * sides
    k = np.tile(np.arange(sides), m - 1)
    k1 = (k + 1) % sides
    a, b, c, e = i + k, i + k1, i + sides + k1, i + sides + k
    T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    return V, T, N


def _merge(parts):
    P, T, N, UV, o = [], [], [], [], 0
    for p in parts:
        P.append(p[0])
        T.append(p[1] + o)
        N.append(p[2])
        if len(p) > 3:
            UV.append(p[3])
        o += len(p[0])
    if not P:
        return None
    return (np.concatenate(P), np.concatenate(T), np.concatenate(N), np.concatenate(UV) if UV else None)


# ---- pollarded tree (INVENTED framework; position/height/crown from the release, "pollarded" from photos) ----------
def pollard(feature_id, dims, anchor, yaw_deg, leaves=False, maker=None):
    """Knobbed pollard framework: short trunk, 4-6 limbs ending in knobs, two secondary limbs per knob ending in
    smaller knobs, thin shoots from each; optional small leaf-card clusters at the shoot tips (summer).
    -> {"wood": (P, T, N, UV), "leaves": (P, T, N, UV) or None} in release ENU."""
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(("o3e-demo9-pollard:" + feature_id).encode())
                                               .digest()[:8], "little"))
    H = float(dims["crown_z1"])
    zb = float(dims["trunk_bottom"])
    r0 = float(np.clip(dims["trunk_r"], 0.17, 0.3))
    rh = max(0.5 * (dims["crown_rx"] + dims["crown_ry"]), 0.8)
    cx, cy = dims["crown_cx"], dims["crown_cy"]
    wood, tips = [], []
    zt = float(np.clip(0.40 * H, 2.2, 4.0))
    top = np.array([cx, cy, zt])
    wood.append(TR._tube([0.0, 0.0, zb], top, r0, 0.85 * r0, 8, TR.BARK_REPEAT_M))

    def knob(p, d, r):
        k = max(1.8 * r, 0.09)                       # pollard head: a fist-sized swelling at every cut
        wood.append(TR._tube(p - 0.08 * d, p + 0.6 * k * d, r, k, 6, TR.BARK_REPEAT_M))
        wood.append(TR._tube(p + 0.6 * k * d, p + 1.9 * k * d, k, 0.15 * k, 6, TR.BARK_REPEAT_M))
        return p + 1.2 * k * d

    n1 = int(rng.integers(4, 7))
    az0 = rng.uniform(0, 2 * np.pi)
    reach = 0.42 * rh
    for i in range(n1):
        az = az0 + 2 * np.pi * i / n1 + rng.uniform(-0.3, 0.3)
        el = np.radians(rng.uniform(30, 48))
        d = np.array([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)])
        L1 = max(0.11 * H / np.sin(el), reach / np.cos(el)) * rng.uniform(0.85, 1.1)
        start = top + [0, 0, -0.15]
        e1 = start + d * L1
        wood.append(TR._tube(start, e1, 0.55 * r0, 0.45 * r0, 6, TR.BARK_REPEAT_M))
        k1 = knob(e1, d, 0.45 * r0)
        for j in range(2):
            az2 = az + rng.uniform(-0.6, 0.6)
            el2 = np.radians(rng.uniform(58, 78))
            d2 = np.array([np.cos(az2) * np.cos(el2), np.sin(az2) * np.cos(el2), np.sin(el2)])
            L2 = 0.07 * H / np.sin(el2) * rng.uniform(0.8, 1.1)
            e2 = k1 + d2 * L2
            if e2[2] > 0.8 * H:
                e2 = k1 + d2 * max((0.8 * H - k1[2]) / max(d2[2], 0.3), 0.3)
            wood.append(TR._tube(k1, e2, 0.32 * r0, 0.28 * r0, 5, TR.BARK_REPEAT_M))
            k2 = knob(e2, d2, 0.28 * r0)
            for _ in range(int(rng.integers(5, 9))):
                az3 = az2 + rng.uniform(-1.2, 1.2)
                el3 = np.radians(rng.uniform(50, 85))
                d3 = np.array([np.cos(az3) * np.cos(el3), np.sin(az3) * np.cos(el3), np.sin(el3)])
                L3 = max(min(rng.uniform(0.7, 1.5), (0.97 * H - k2[2]) / max(d3[2], 0.3)), 0.25)
                e3 = k2 + d3 * L3
                wood.append(TR._tube(k2, e3, 0.014, 0.006, 3, TR.BARK_REPEAT_M))
                tips.append((e3, d3))
    leaf = []
    if leaves:
        for p, d in tips:
            for _ in range(2):
                leaf.append(_card(rng, p - d * rng.uniform(0.0, 0.35) + rng.normal(0, 0.12, 3), d,
                                  rng.uniform(0.55, 0.8), maker))
    th = np.radians(yaw_deg)
    c, s = np.cos(th), np.sin(th)
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    out = {}
    for key, parts in (("wood", wood), ("leaves", leaf)):
        m = _merge(parts)
        out[key] = None if m is None else (m[0] @ R.T + anchor, m[1], TR._unit(m[2] @ R.T), m[3])
    out["shoots"] = len(tips)
    return out


def _card(rng, p, out_dir, size, maker):
    """One two-sided leaf card (both windings), like trees.TreeMaker._cards (normals lean outward and up)."""
    nrm = TR._unit(out_dir + rng.normal(0, 0.7, 3) + [0, 0, 0.3])
    v = out_dir - np.dot(out_dir, nrm) * nrm
    v = TR._unit(v if np.linalg.norm(v) > 1e-3 else np.cross(nrm, [1.0, 0.0, 0.0]))
    u = np.cross(v, nrm)
    h = size / 2
    corners = np.array([p - u * h - v * h, p + u * h - v * h, p + u * h + v * h, p - u * h + v * h])
    u0, u1, v0, v1 = (maker or TR.TreeMaker).uv_rect("broad_a" if rng.uniform() < 0.5 else "broad_b")
    UV = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])
    N = np.tile(TR._unit(out_dir + [0, 0, 0.25]), (4, 1))
    T = np.array([[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]])
    return np.concatenate([corners, corners]), T, np.concatenate([N, N]), np.concatenate([UV, UV])


# ---- the builder -------------------------------------------------------------------------------------------------------
class Street:
    def __init__(self, rel, spec_path, lane, s, log=print):
        self.rel = rel
        self.spec = load_spec(spec_path)
        self.lane = np.asarray(lane, np.float64)
        self.s = np.asarray(s, np.float64)
        self.log = log
        fwd, _, label = release_forward(rel)
        self.fwd = fwd
        self.report = {"style": STYLE_VERSION, "spec_sha256": self.spec["_digest"], "georef": label,
                       "sources": {k: {f: v[f] for f in ("sha256", "licence", "attribution") if f in v}
                                   for k, v in sorted(self.spec.get("sources", {}).items())}}
        d = self.spec["_data"]
        if "bgt_spoor" not in d:
            raise StreetError("spec declares no bgt_spoor source")
        tags = osm_tram_tags(d.get("osm_street", {}))
        self.report["osm_tram_tags"] = tags
        if tags["gauges"] != ["1435"]:
            raise StreetError(f"OSM tram gauge tags {tags['gauges']}: the rail gauge is not established")
        self.gauge = GAUGE_DEFAULT_M
        self.wired = tags["electrified"] == ["contact_line"]
        rows = rel.instances["rows"]
        anchors = rel.frame.ecef_q_to_local(np.array([r["anchor_q"] for r in rows], np.int64)) if rows else \
            np.zeros((0, 3))
        self.rows, self.anchors = rows, anchors
        self.pollard_trees = self._match_pollards()

    def to_level(self, rd_xy):
        rd = np.asarray(rd_xy, np.float64).reshape(-1, 2)
        return self.fwd(rd[:, 0], rd[:, 1], np.zeros(len(rd)))

    def _match_pollards(self) -> dict:
        ob = self.spec.get("observations", {}).get("pollarded_trees")
        out = {}
        if not ob:
            return out
        radius = float(ob.get("match_radius_m", 1.0))
        trees = [i for i, r in enumerate(self.rows) if r["class"] == "tree"]
        if not trees:
            self.report["pollards"] = {"observed": len(ob["trees"]), "matched": 0, "unmatched": len(ob["trees"])}
            return out
        TA = self.anchors[trees, :2]
        unmatched = 0
        for t in ob["trees"]:
            p = self.to_level([t["rd_xy"]])[0, :2]
            dd = np.linalg.norm(TA - p, axis=1)
            k = int(dd.argmin())
            if dd[k] <= radius and self.rows[trees[k]]["feature_id"] not in out:
                out[self.rows[trees[k]]["feature_id"]] = trees[k]
            else:
                unmatched += 1
        self.report["pollards"] = {"observed": len(ob["trees"]), "matched": len(out), "unmatched": unmatched,
                                   "label": ob.get("label", "OBSERVED (photo)"),
                                   "images": [i["id"] for i in ob.get("images", [])]}
        return out

    def pollard_meshes(self, leaves, maker=None):
        """Yield (feature_id, meshes) for every matched observed tree with released crown/trunk dims."""
        assets = self.rel.asset_meshes()
        for fid in sorted(self.pollard_trees):
            r = self.rows[self.pollard_trees[fid]]
            parts = assets.get(r["asset_id"])
            dims = TR.released_dims(parts, np.array(r["scale_ppm"], np.float64) / 1e6) if parts else None
            if dims is None:
                continue
            yield fid, pollard(fid, dims, self.anchors[self.pollard_trees[fid]], r["yaw_mdeg"] / 1000.0, leaves,
                               maker)

    def tracks(self, ground: CK.Ground):
        """-> dict(material -> (P, T, N)) for rails/grooves/wires, plus arms (steel) from wired masts."""
        lines = tram_lines(self.spec["_data"]["bgt_spoor"])
        lane3, _ = resample(self.lane, self.s, 1.0)                 # by arc length (x, y, z together)
        laneR, lane_z = lane3[:, :2], lane3[:, 2]
        g2 = self.gauge / 2
        acc = {k: [] for k in COLOURS}
        wire_pts = []                                     # (x, y, z_wire, run id)
        st = {"bgt_tracks_current": len(lines), "runs": 0, "track_m": 0.0, "rail_samples": 0,
              "rail_samples_no_floor": 0, "wire_m": 0.0}
        run_id = 0
        for lid, rd in lines:
            C_all = resample2(self.to_level(rd)[:, :2], RAIL_STEP_M)
            dist, _ = nearest(C_all, laneR)
            inside = dist <= CORRIDOR_M
            if inside.sum() < 2:
                continue
            idx = np.nonzero(inside)[0]
            for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1):
                if len(run) < 2:
                    continue
                C = C_all[run]
                n, _ = left_normals(C)
                _, k0 = nearest(C[:1], laneR)
                zr = []
                for sg in (1.0, -1.0):
                    Rc = C + n * sg * (g2 + HEAD_W_M / 2)
                    z, _, _ = CK.sample_line(ground, np.column_stack([Rc, np.zeros(len(Rc))]), float(lane_z[k0[0]]))
                    zr.append(z)
                    ok = np.isfinite(z)
                    valid = ok[:-1] & ok[1:] & (np.abs(np.diff(np.where(ok, z, 0.0))) <= RAIL_MAX_DZ_M)
                    st["rail_samples"] += len(z)
                    st["rail_samples_no_floor"] += int((~ok).sum())
                    zz = np.where(ok, z, 0.0) + RAIL_LIFT_M
                    for a, b, mat in ((g2, g2 + HEAD_W_M, "o3e_v_street_rail"),
                                      (g2 - GROOVE_W_M, g2, "o3e_v_street_groove"),
                                      (g2 - GROOVE_W_M - LIP_W_M, g2 - GROOVE_W_M, "o3e_v_street_rail")):
                        if valid.any():
                            acc[mat].append(strip(C, n, zz, sg * a, sg * b, valid))
                st["runs"] += 1
                st["track_m"] += float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum())
                if not self.wired:
                    continue
                zc = np.nanmean(np.stack(zr), axis=0) if np.isfinite(np.stack(zr)).any() else np.full(len(C), np.nan)
                ok = np.isfinite(zc)
                if ok.sum() < 2:
                    continue
                k = np.ones(WIRE_SMOOTH)
                zs = np.convolve(np.where(ok, zc, 0.0), k, "same") / np.maximum(np.convolve(ok.astype(float), k, "same"), 1e-9)
                sel = np.unique(np.concatenate([np.arange(0, len(C), int(WIRE_STEP_M / RAIL_STEP_M)), [len(C) - 1]]))
                W = np.column_stack([C[sel], zs[sel] + WIRE_H_M])
                okw = ok[sel]
                for piece in np.split(np.arange(len(W)), np.nonzero(~okw)[0]):
                    piece = piece[okw[piece]]
                    if len(piece) >= 2:
                        acc["o3e_v_street_wire"].append(polytube(W[piece], WIRE_R_M, 4))
                        st["wire_m"] += float(np.linalg.norm(np.diff(W[piece][:, :2], axis=0), axis=1).sum())
                        wire_pts.append(np.column_stack([W[piece], np.full(len(piece), run_id)]))
                run_id += 1
        out = {k: _merge(v) for k, v in acc.items()}
        arms, ast = self._arms(np.concatenate(wire_pts) if wire_pts else np.zeros((0, 4)))
        out["o3e_v_street_steel"] = arms
        st.update(ast)
        st["track_m"] = round(st["track_m"], 1)
        st["wire_m"] = round(st["wire_m"], 1)
        self.report["tracks"] = st
        return out

    def _arms(self, WP):
        st = {"masts_considered": 0, "arms": 0, "arms_two_tracks": 0, "masts_too_low": 0}
        parts = []
        if not len(WP):
            return None, st
        for r, a in zip(self.rows, self.anchors):
            if r["class"] not in MAST_CLASSES:
                continue
            d = np.linalg.norm(WP[:, :2] - a[:2], axis=1)
            k = int(d.argmin())
            if not (ARM_MIN_M <= d[k] <= ARM_MAX_M):
                continue
            st["masts_considered"] += 1
            u = (WP[k, :2] - a[:2]) / d[k]
            feet = [k]
            for rid in np.unique(WP[:, 3]):
                if rid == WP[k, 3]:
                    continue
                m = np.nonzero(WP[:, 3] == rid)[0]
                j = m[int(d[m].argmin())]
                v = (WP[j, :2] - a[:2]) / max(d[j], 1e-9)
                if d[k] + 1.0 < d[j] <= d[k] + ARM_FAR_M and float(v @ u) >= np.cos(np.radians(20)):
                    feet.append(j)
            far = max(feet, key=lambda j: d[j])
            z_arm = float(max(WP[j, 2] for j in feet)) + ARM_ABOVE_WIRE_M
            if a[2] + r["height_mm"] / 1000.0 < z_arm + 0.1:
                st["masts_too_low"] += 1
                continue
            p0 = np.array([a[0] + u[0] * 0.05, a[1] + u[1] * 0.05, z_arm])
            p1 = np.array([a[0] + u[0] * (d[far] + 0.35), a[1] + u[1] * (d[far] + 0.35), z_arm])
            parts.append(TR._tube(p0, p1, ARM_R_M, 0.8 * ARM_R_M, 6, 1.0))
            for j in feet:
                parts.append(TR._tube([WP[j, 0], WP[j, 1], z_arm], [WP[j, 0], WP[j, 1], WP[j, 2] + WIRE_R_M],
                                      0.012, 0.012, 4, 1.0))
            st["arms"] += 1
            st["arms_two_tracks"] += int(len(feet) > 1)
        m = _merge(parts)
        return (None if m is None else m[:3]), st
