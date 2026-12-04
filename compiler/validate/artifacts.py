"""Delivered-artifact loading (VAL-1). Reads a release directory only: manifest.json, collision.o3col, visual.glb,
features.arrow (or legacy features.json), provenance.json. Product bytes are decoded only through
compiler/product_formats.py (BIN-1: o3e.features v2 / o3col v2, plus the v1 formats of existing baselines). Every product file is hashed and compared with manifest.products before anything is
judged (IntegrityError otherwise). Nothing here imports compiler construction code (scene*, meshing, pipeline_real)."""
from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely

from .. import product_formats as pf
from ..coordinates import Q, FrameError, LocalFrame
from .policy import DEFAULT_POLICY, ELEVATED_CLASSES

FALLBACK_ERR_M = 1e-9
PRODUCT_FILES = ("collision.o3col", "features.arrow", "features.json", "provenance.json", "visual.glb")


class IntegrityError(ValueError):
    pass


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def resolve_release(path) -> Path:
    """A release directory (has manifest.json) or a build directory (follow the committed CURRENT ref)."""
    p = Path(path)
    if (p / "manifest.json").is_file():
        return p
    if (p / "CURRENT").is_file():
        from ..workspace import read_current, release_dir       # read-only resolution, verifies the commit
        cur = read_current(p)
        if cur is None:
            raise IntegrityError(f"{p}: no committed CURRENT")
        return release_dir(p, cur)
    raise IntegrityError(f"{p}: neither a release dir (manifest.json) nor a build dir (CURRENT)")


def artifact_digests(rel: Path) -> dict:
    """sha256 of manifest + every product present; mismatch with manifest.products -> IntegrityError."""
    man_b = (rel / "manifest.json").read_bytes()
    man = json.loads(man_b)
    out = {"manifest.json": "sha256:" + hashlib.sha256(man_b).hexdigest()}
    prods = man.get("products", {})
    bad = []
    for name in PRODUCT_FILES:
        fp = rel / name
        if not fp.is_file():
            if name in prods:
                bad.append(f"{name}: missing")
            continue
        d = sha256_file(fp)
        out[name] = d
        want = prods.get(name, {}).get("digest")
        if want is None:
            bad.append(f"{name}: not bound by manifest.products")
        elif want != d:
            bad.append(f"{name}: digest {d} != manifest {want}")
    if bad:
        raise IntegrityError("; ".join(bad))
    return out


def parse_o3col(b: bytes, frame=None):
    """-> (header, local ENU float64 vertices, triangles, surface index per triangle); o3col v1 or v2. v2 vertices are
    the shipped int32 quanta offsets decoded with the release frame (the authority's own decode, so collision ==
    features exactly); without a frame the header's frame record is used. Malformed bytes -> IntegrityError."""
    try:
        col = pf.read_o3col(b)
        if col["version"] == 1:
            V = col["V_enu"]
        else:
            fr = frame if isinstance(frame, LocalFrame) else None
            if fr is None:
                fr, _ = _frame(col["header"]["frame_record"])
            elif fr.digest != col["header"]["frame"]:
                raise IntegrityError("collision.o3col: frame differs from the release frame")
            V = fr.ecef_q_to_local(col["q"]) if len(col["q"]) else np.zeros((0, 3))
    except pf.ProductFormatError as e:
        raise IntegrityError(str(e)) from None
    return col["header"], V, col["T"], col["S"]


def parse_glb(b: bytes) -> dict:
    """feature_id -> (ENU float64 positions decoded from float32, triangles or None for lines)."""
    magic, ver, total = struct.unpack("<4sII", b[:12])
    if magic != b"glTF" or ver != 2 or total != len(b):
        raise IntegrityError("visual.glb: bad header")
    jl, jt = struct.unpack("<I4s", b[12:20])
    js = json.loads(b[20:20 + jl])
    o = 20 + jl
    bl, bt = struct.unpack("<I4s", b[o:o + 8])
    binary = b[o + 8:o + 8 + bl]
    acc, views = js["accessors"], js["bufferViews"]

    def read(i, dt, w):
        a, v = acc[i], views[acc[i]["bufferView"]]
        arr = np.frombuffer(binary, dt, a["count"] * w, v["byteOffset"] + a.get("byteOffset", 0))
        return arr.reshape(-1, w) if w > 1 else arr

    out = {}
    for node in js["nodes"]:
        prim = js["meshes"][node["mesh"]]["primitives"][0]
        g = read(prim["attributes"]["POSITION"], "<f4", 3).astype(np.float64)
        enu = np.stack([g[:, 0], -g[:, 2], g[:, 1]], axis=1)           # glTF (x,y,z) = ENU (e,u,-n)
        tri = read(prim["indices"], "<u4", 1).astype(np.int64).reshape(-1, 3) if prim.get("mode", 4) == 4 else None
        out[node["extras"]["feature_id"]] = (enu, tri, js["asset"].get("extras", {}))
    return out


def _attrs(f) -> dict:
    return {k: v for k, v in f.get("attributes", [])}


def level_of(cls: str, attrs: dict) -> int:
    lv = attrs.get("bgt_level", attrs.get("level", 0))
    try:
        lv = int(lv)
    except (TypeError, ValueError):
        lv = 0
    if cls in ELEVATED_CLASSES and lv < 1:
        lv = 1
    return lv


@dataclass
class Scene:
    """Judged geometry: one triangle soup (collision product) + per-feature semantics."""
    fids: list
    cls: np.ndarray            # per feature (object array of str)
    attrs: list                # per feature dict
    level: np.ndarray          # per feature int
    V: np.ndarray              # (n,3) ENU metres
    T: np.ndarray              # (m,3) vertex indices
    S: np.ndarray              # (m,) feature index per triangle
    relations: list = field(default_factory=list)   # dicts: over, under, min_clearance_mm, relation_id
    lines: dict = field(default_factory=dict)       # fid -> (k,3) ENU polyline
    meta: dict = field(default_factory=dict)
    ext: list = field(default_factory=list)          # per feature: [[source_id, key], ...] (features.json external_keys)
    assertions: list = field(default_factory=list)   # per feature: {aspect: OBSERVED|INFERRED} (features.json)
    _cache: dict = field(default_factory=dict)

    # ----- per-triangle derived arrays (lazy) -----
    def _tri(self):
        if "tri" not in self._cache:
            P = self.V[self.T]                                        # (m,3,3)
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            ln = np.linalg.norm(n, axis=1)
            self._cache["tri"] = (P, n, ln)
        return self._cache["tri"]

    @property
    def P(self):
        return self._tri()[0]

    @property
    def normal(self):
        return self._tri()[1]

    @property
    def area(self):
        return 0.5 * self._tri()[2]

    def vertical_mask(self, policy=DEFAULT_POLICY):
        P, n, ln = self._tri()
        with np.errstate(invalid="ignore", divide="ignore"):
            return ~(np.abs(n[:, 2]) >= policy.vertical_sin * ln) | (ln == 0)

    def up_mask(self, policy=DEFAULT_POLICY):
        return (~self.vertical_mask(policy)) & (self.normal[:, 2] > 0)

    def down_mask(self, policy=DEFAULT_POLICY):
        return (~self.vertical_mask(policy)) & (self.normal[:, 2] < 0)

    def tri_class(self):
        return self.cls[self.S]

    def tri_level(self):
        return self.level[self.S]

    def feature_mask(self, classes=None, levels=None):
        m = np.ones(len(self.fids), bool)
        if classes is not None:
            m &= np.isin(self.cls, list(classes))
        if levels is not None:
            m &= levels(self.level)
        return m

    # ----- planes and point location over non-vertical triangles -----
    def planes(self):
        """z = a*x + b*y + c for every triangle (NaN for vertical ones)."""
        if "planes" not in self._cache:
            P, n, ln = self._tri()
            with np.errstate(invalid="ignore", divide="ignore"):
                a = -n[:, 0] / n[:, 2]
                b = -n[:, 1] / n[:, 2]
                c = P[:, 0, 2] - a * P[:, 0, 0] - b * P[:, 0, 1]
            vm = self.vertical_mask()
            a[vm] = b[vm] = c[vm] = np.nan
            self._cache["planes"] = (a, b, c)
        return self._cache["planes"]

    def z_on(self, tri_idx, x, y):
        a, b, c = self.planes()
        return a[tri_idx] * x + b[tri_idx] * y + c[tri_idx]

    def tri_polys(self):
        if "polys" not in self._cache:
            P = self.P
            ring = np.concatenate([P[:, :, :2], P[:, :1, :2]], axis=1)
            nv = ~self.vertical_mask()
            polys = np.empty(len(P), dtype=object)
            polys[nv] = shapely.polygons(ring[nv])
            self._cache["polys"] = (polys, np.flatnonzero(nv))
        return self._cache["polys"]

    def tri_tree(self):
        if "tree" not in self._cache:
            polys, idx = self.tri_polys()
            self._cache["tree"] = (shapely.STRtree(polys[idx]), idx)
        return self._cache["tree"]

    def surfaces_at(self, xy, tri_mask=None):
        """All non-vertical triangles whose closed plan projection contains each point.
        Returns (point index, triangle index, z)."""
        tree, idx = self.tri_tree()
        pts = shapely.points(np.asarray(xy, float))
        pi, ti = tree.query(pts, predicate="intersects")
        ti = idx[ti]
        if tri_mask is not None:
            k = tri_mask[ti]
            pi, ti = pi[k], ti[k]
        xy = np.asarray(xy, float)
        return pi, ti, self.z_on(ti, xy[pi, 0], xy[pi, 1])

    def surfaces_near(self, xy, dist, tri_mask=None):
        """Non-vertical triangles within `dist` (plan) of each point; z from the triangle's plane AT the point
        (extrapolated by <= dist). Returns (point index, triangle index, z)."""
        tree, idx = self.tri_tree()
        xy = np.asarray(xy, float)
        pi, ti = tree.query(shapely.points(xy), predicate="dwithin", distance=dist)
        ti = idx[ti]
        if tri_mask is not None:
            k = tri_mask[ti]
            pi, ti = pi[k], ti[k]
        return pi, ti, self.z_on(ti, xy[pi, 0], xy[pi, 1])

    def extent_rect(self):
        """Minimum rotated rectangle of every delivered vertex in plan: the delivered region extent."""
        if "extent" not in self._cache:
            hull = shapely.convex_hull(shapely.multipoints(self.V[:, :2])) if len(self.V) else shapely.Polygon()
            self._cache["extent"] = shapely.minimum_rotated_rectangle(hull)
        return self._cache["extent"]


class _LegacyFrame:
    """Minimal decoder for frame records the current coordinate module refuses (e.g. pre-GEO-1 CRS labels):
    ENU = (q - origin) * Q @ basis^T. Only used for features.json -> ENU; recorded in the report."""
    def __init__(self, r):
        self.origin = np.array(r["origin_q"], dtype=np.int64)
        self.basis = np.array([float.fromhex(h) for h in r["basis_hex"]], dtype=np.float64).reshape(3, 3)

    def ecef_q_to_local(self, q):
        d = (np.asarray(q, np.int64) - self.origin).astype(np.float64) * Q
        return d @ self.basis.T


def _frame(rec):
    try:
        return LocalFrame.from_record(rec), "coordinates.LocalFrame"
    except FrameError as e:
        return _LegacyFrame(rec), f"fallback decoder ({e})"


def load_scene(rel: Path, digests: dict, check_products: bool = True):
    """Build the Scene from the release + the product-consistency facts used by the geometry check."""
    rel = Path(rel)
    man = json.loads((rel / "manifest.json").read_bytes())
    frame, frame_decoder = _frame(man["frame"]["record"])
    try:
        feat_file, fdec = pf.find_features(rel)
    except pf.ProductFormatError as e:
        raise IntegrityError(str(e)) from None
    feats = fdec["features"]
    if fdec["frame_record"] is not None and fdec["frame_record"] != man["frame"]["record"]:
        raise IntegrityError(f"{feat_file}: frame record differs from manifest.frame")
    header, V, T, S_surf = parse_o3col((rel / "collision.o3col").read_bytes(), frame)
    fids = [f["feature_id"] for f in feats]
    fidx = {f: i for i, f in enumerate(fids)}
    table = header["surfaces"]
    surf_to_f = np.array([fidx.get(s["feature_id"], -1) for s in table], dtype=np.int64)
    consistency = {"surface_table_unknown_ids": int((surf_to_f < 0).sum()),
                   "surface_class_mismatch": sum(1 for s in table if s["feature_id"] in fidx and
                                                 feats[fidx[s["feature_id"]]]["class"] != s["class"])}
    S = surf_to_f[S_surf] if len(S_surf) else S_surf
    cls = np.array([f["class"] for f in feats], dtype=object)
    attrs = [_attrs(f) for f in feats]
    level = np.array([level_of(c, a) for c, a in zip(cls, attrs)], dtype=np.int64)
    lines = {}
    enu_feat = {}
    for f in feats:
        q = np.asarray(f["positions_q"], dtype=np.int64).reshape(-1, 3)
        enu = frame.ecef_q_to_local(q) if len(q) else np.zeros((0, 3))
        tri = np.asarray(f["triangles"], dtype=np.int64).reshape(-1, 3)
        if not len(tri):
            lines[f["feature_id"]] = enu
        enu_feat[f["feature_id"]] = (enu, tri)
    # product consistency: collision vs features.json (exact), glb vs features.json (<= declared error)
    col_err, col_tri_mismatch = 0.0, 0
    order = np.argsort(S, kind="stable") if len(S) else S
    starts = np.searchsorted(S[order], np.arange(len(fids) + 1)) if len(S) else np.zeros(len(fids) + 1, int)
    for i, fid in enumerate(fids):
        enu, tri = enu_feat[fid]
        ct = T[order[starts[i]:starts[i + 1]]]
        if len(tri) != len(ct):
            col_tri_mismatch += 1
            continue
        if len(tri):
            got = V[ct]
            want = enu[tri]
            col_err = max(col_err, float(np.max(np.abs(got - want))))
    # exact equality is required when the same LocalFrame decoder is used; the fallback decoder's different
    # float evaluation order is bounded by FALLBACK_ERR_M (|d| < 2^31 q: rounding << 1e-9 m)
    consistency.update({"collision_max_abs_err_m": col_err, "collision_triangle_count_mismatch": col_tri_mismatch,
                        "collision_err_bound_m": 0.0 if isinstance(frame, LocalFrame) else FALLBACK_ERR_M})
    if check_products and (rel / "visual.glb").is_file():
        glb = parse_glb((rel / "visual.glb").read_bytes())
        g_err, g_missing, g_tri = 0.0, 0, 0
        line_off = None
        for fid in fids:
            if fid not in glb:
                g_missing += 1
                continue
            enu, tri = enu_feat[fid]
            genu, gtri, extras = glb[fid]
            if gtri is None:                                     # line: exporter lift is declared in the asset extras
                line_off = extras.get("o3e_line_offset_mm", 0) / 1000.0
                genu = genu - np.array([0.0, 0.0, line_off])
            elif len(gtri) != len(tri) or not np.array_equal(gtri, tri):
                g_tri += 1
                continue
            if len(enu) != len(genu):
                g_tri += 1
                continue
            if len(enu):
                g_err = max(g_err, float(np.max(np.abs(genu - enu))))
        consistency.update({"visual_max_abs_err_m": g_err, "visual_missing_features": g_missing,
                            "visual_topology_mismatch": g_tri, "visual_line_offset_m": line_off})
    rels = []
    pv = rel / "provenance.json"
    if pv.is_file():
        for r in json.loads(pv.read_bytes()).get("relations", []):
            rels.append({k: r.get(k) for k in ("relation_id", "kind", "over", "under", "min_clearance_mm")})
    meta = {"release_dir": str(rel), "region": man.get("region"), "feature_product": feat_file,
            "collision_format": header.get("format", "o3col@1"), "frame_digest": man["frame"].get("digest"),
            "consistency": consistency, "digests": digests, "frame_decoder": frame_decoder,
            "frame_record": man["frame"]["record"], "scene_report": (man.get("scene") or {}).get("report", {}),
            "config": man.get("config", {}), "inputs": man.get("inputs", [])}
    return Scene(fids=fids, cls=cls, attrs=attrs, level=level, V=np.ascontiguousarray(V), T=T, S=S,
                 relations=rels, lines=lines, meta=meta,
                 ext=[[list(k) for k in f.get("external_keys", [])] for f in feats],
                 assertions=[{a: v for a, v in f.get("assertions", [])} for f in feats])


def visual_scene(scene: Scene):
    """The same Scene with vertex positions from visual.glb (float32, per feature; topology proven equal to the
    feature product by load_scene). None when the scene has no release directory or no glb. Collision vertices shared
    by several features take the glb position of the last feature written (the same ENU value rounds to the same
    float32, so shared vertices agree up to the exporter's declared error)."""
    import dataclasses
    rd = scene.meta.get("release_dir")
    if not rd or not (Path(rd) / "visual.glb").is_file():
        return None
    glb = parse_glb((Path(rd) / "visual.glb").read_bytes())
    Vv = scene.V.copy()
    order = np.argsort(scene.S, kind="stable")
    starts = np.searchsorted(scene.S[order], np.arange(len(scene.fids) + 1))
    for i, fid in enumerate(scene.fids):
        g = glb.get(fid)
        ct = scene.T[order[starts[i]:starts[i + 1]]]
        if g is None or g[1] is None or len(g[1]) != len(ct):
            continue
        Vv[ct] = g[0][g[1]]
    return dataclasses.replace(scene, V=Vv, _cache={})


def scene_from_features(features: list, relations=(), lines=None, meta=None) -> Scene:
    """Synthetic scenes for tests: features = [{feature_id, class, attrs, V (k,3) ENU, T (j,3)}]."""
    Vs, Ts, Ss = [], [], []
    base = 0
    for i, f in enumerate(features):
        v = np.asarray(f["V"], float).reshape(-1, 3)
        t = np.asarray(f["T"], np.int64).reshape(-1, 3)
        Vs.append(v)
        Ts.append(t + base)
        Ss.append(np.full(len(t), i, np.int64))
        base += len(v)
    cls = np.array([f["class"] for f in features], dtype=object)
    attrs = [dict(f.get("attrs", {})) for f in features]
    return Scene(fids=[f["feature_id"] for f in features], cls=cls, attrs=attrs,
                 level=np.array([level_of(c, a) for c, a in zip(cls, attrs)], np.int64),
                 V=np.concatenate(Vs) if Vs else np.zeros((0, 3)), T=np.concatenate(Ts) if Ts else np.zeros((0, 3), int),
                 S=np.concatenate(Ss) if Ss else np.zeros(0, int), relations=list(relations),
                 lines=dict(lines or {}), meta=dict(meta or {"consistency": None}),
                 ext=[[list(k) for k in f.get("ext", [])] for f in features],
                 assertions=[dict(f.get("assertions", {})) for f in features])
