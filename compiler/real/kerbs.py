"""M3-T3: walkable-only surface class and kerbs (design: compiler/real/DESIGN_M3T3.md; decision P).

Class: with params.walkable_class, BGT wegdeel footways / cycle paths / stairs (functie voetpad, voetpad op trap,
fietspad, voetgangersgebied, ruiterpad) and NVDB Gangveg / Fortau / Trapp / Gang- og sykkelveg / Sykkelveg are emitted
as class "footway" (walkable, NOT drivable); carriageways (rijbaan*, parkeervlak, OV-baan, woonerf, NVDB car roles) stay
"road". Validators: road_road_steps applies to drivable pairs only; drivable|walkable joints are kerb joints.

Kerbs (Rotterdam, params.kerbs = "dtm", TIN ground): the ground is two TINs (terrain_adaptive.KerbTinField). The
shared boundary between carriageway pieces and draped non-carriageway pieces is split into connected components; ONE
decision per component (the exact gate makes flat surfaces sharing an edge at 0 < |dz| <= T = 50 mm one surface, so a
kerb can be neither lower than kerb_gate_min = T + 1 mm nor taper to zero along a shared edge):
  kerb      observed kerb votes (both domains observed within kerb_obs_reach, d = G_R - G_C in [kerb_min, kerb_max],
            kerb-eligible rest pieces) outnumber observed flush votes (|d| < kerb_min); per vertex h = d where observed in
            [kerb_gate_min, kerb_max] (OBSERVED height), raised to kerb_gate_min where observed 40-50 mm, else the
            component median (INFERRED);
  kerb (INFERRED) no observed vertex in the component and it touches a footway: h = kerb_default (LOCAL-MEASURED
            median of observed kerbs);
  flush     otherwise: the rest side takes G_C (one height; carriageway unchanged).
Kerb walls (class "kerb", vertical, collision = physical) close every shared edge of a kerb component, from the
carriageway's draped edge to the rest piece's draped edge: both are evaluated by the SAME drape functions, so wall and
surfaces share vertices exactly. No lip geometry (visual-only detail not emitted)."""
from __future__ import annotations

import numpy as np
import shapely

from . import meshing
from ..observations import Kind

KERBS_VERSION = "kerbs@1"
STEP_EVIDENCE = {
    "kerb-dtm": "PRESERVES",          # kerb wall between the two domain TINs' heights, both fitted to observed nodes
    "kerb-default-height": "INFERS",  # rest side lifted by the declared default (no DTM support on both sides)
    "kerb-flush-weld": "INFERS",      # rest-side boundary vertex set to the carriageway height (one height)
}
WALKABLE_ONLY_NL = ("voetpad", "fietspad", "voetganger", "ruiterpad")
KERB_ELIGIBLE_INPUTS = ("bgt_wegdeel", "bgt_ondersteunendwegdeel", "bgt_begroeidterreindeel",
                        "bgt_onbegroeidterreindeel")
DRAPED_SKIP = ("bgt_waterdeel", "bgt_pand", "bgt_overbruggingsdeel")


def walkable_only_nl(props: dict) -> bool:
    f = (props.get("functie") or "").lower()
    return any(s in f for s in WALKABLE_ONLY_NL)


def surface_class(P: dict, inp: str, props: dict, cls: str) -> str:
    """Decision P class for an emitted NL surface (only with params.walkable_class)."""
    if P.get("walkable_class") and cls == "road" and inp == "bgt_wegdeel" and walkable_only_nl(props):
        return "footway"
    return cls


def carriage_sources(P: dict, vec: dict) -> list:
    """Level-0 carriageway source polygons (the G_C domain); [] unless kerbs are enabled."""
    if not P.get("walkable_class") or P.get("kerbs") != "dtm":
        return []
    return [r.geom for r in vec.get("bgt_wegdeel", []) if r.level == 0 and r.geom.area > 0
            and not walkable_only_nl(r.props)]


def is_carriage_piece(p) -> bool:
    return p.inp == "bgt_wegdeel" and p.level == 0 and not walkable_only_nl(p.rec.props)


def _keys(x, y):
    kx, ky = meshing.lattice_key(x, y)
    return kx * (1 << 32) + ky


def _ring_edges(faces):
    """Directed boundary edges of polygons (exterior CCW, holes CW): arrays a_xy, b_xy, a_key, b_key, face index."""
    A, B, F = [], [], []
    for i, g in enumerate(faces):
        g = shapely.orient_polygons(g)
        for r in meshing.rings_of(g):
            A.append(r[:-1])
            B.append(r[1:])
            F.append(np.full(len(r) - 1, i))
    if not A:
        z = np.zeros((0, 2))
        return z, z, np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.int64)
    A, B = np.concatenate(A), np.concatenate(B)
    return A, B, _keys(A[:, 0], A[:, 1]), _keys(B[:, 0], B[:, 1]), np.concatenate(F)


def _components(uk, ka, kb):
    """Connected components (union-find) of the shared-edge graph over the sorted unique vertex keys uk."""
    parent = np.arange(len(uk))
    ia, ib = np.searchsorted(uk, ka), np.searchsorted(uk, kb)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(ia.tolist(), ib.tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    roots = np.array([find(i) for i in range(len(uk))], np.int64)
    return np.unique(roots, return_inverse=True)[1] if len(roots) else roots


class _Blend:
    """Lowering field: at a point p, the value interpolated along the nearest shared edge (per-vertex values delta,
    linear along the edge) times max(0, 1 - dist / L). Exactly delta(v) at shared vertices; 0 beyond L."""

    def __init__(self, ea, eb, uk, ka, kb, delta, L):
        self.A, self.B, self.L = ea, eb, L
        self.da = delta[np.searchsorted(uk, ka)]
        self.db = delta[np.searchsorted(uk, kb)]
        # ALL shared edges are indexed (not only those with a correction): a shared vertex must read its own edges
        # (distance 0, value delta(v)); indexing only corrected edges let a vertex read a neighbour's correction
        # (sub-T steps and tapers along shared edges: exact gate DOUBLE_OWNERSHIP, LOCAL-MEASURED smoke4)
        self.tree = shapely.STRtree(shapely.linestrings(np.stack([self.A, self.B], axis=1)))

    def __call__(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        shp = x.shape
        x, y = x.ravel(), y.ravel()
        out = np.zeros(len(x))
        if not len(x):
            return out.reshape(shp)
        pi, ei = self.tree.query_nearest(shapely.points(np.column_stack([x, y])), max_distance=self.L,
                                         all_matches=False)
        if len(pi):
            A, B = self.A[ei], self.B[ei]
            d = B - A
            l2 = np.maximum((d * d).sum(axis=1), 1e-18)
            P = np.column_stack([x[pi], y[pi]])
            t = np.clip(((P - A) * d).sum(axis=1) / l2, 0.0, 1.0)
            dist = np.hypot(*(P - (A + t[:, None] * d)).T)
            val = (self.da[ei] + t * (self.db[ei] - self.da[ei])) * np.maximum(0.0, 1.0 - dist / self.L)
            out[pi] = val
        return out.reshape(shp)


def _shore(sb, x, y, z):
    sh = getattr(sb, "_shore", None)
    if sh is not None and len(sh):
        on = np.isin(_keys(x, y), sh)
        z = np.where(on, np.maximum(z, sb._shore_z), z)
    return z


class Kerbs:
    """Per-scene kerb decisions (built once after the level-0 partition and the ground)."""

    def __init__(self, sb):
        self.sb = sb
        P = sb.P
        f = sb.field
        self.hmin, self.hmax = P.get("kerb_min_mm", 40) / 1000.0, P.get("kerb_max_mm", 250) / 1000.0
        self.hdef = P.get("kerb_default_mm", 83) / 1000.0
        self.gate_min = P.get("kerb_gate_min_mm", 51) / 1000.0     # exact gate T + 1 mm (EDGE-1 pier-gap precedent)
        L0 = sb.levels.get(0, [])
        self.cpieces = [p for p in L0 if is_carriage_piece(p)]
        rpieces = [p for p in L0 if not is_carriage_piece(p) and p.inp not in DRAPED_SKIP]
        cf = [g for p in self.cpieces for g in p.faces]
        cpid = np.concatenate([np.full(len(p.faces), i) for i, p in enumerate(self.cpieces)]) if self.cpieces else \
            np.zeros(0, np.int64)
        rf = [g for p in rpieces for g in p.faces] + list(sb.unowned.get(0, []))
        rinp = [p.inp for p in rpieces for _ in p.faces] + ["unowned"] * len(sb.unowned.get(0, []))
        rfw = [p.inp == "bgt_wegdeel" for p in rpieces for _ in p.faces] + [False] * len(sb.unowned.get(0, []))
        ca, cb, cka, ckb, cfi = _ring_edges(cf)
        ra, rb, rka, rkb, rfi = _ring_edges(rf)
        # shared C|R edges: a C boundary edge a->b coincides with an R edge b->a (opposite orientation)
        rmap = {}
        for k1, k2, fi in zip(rka.tolist(), rkb.tolist(), rfi.tolist()):
            rmap.setdefault((k2, k1), fi)
        sel = [n for n, (k1, k2) in enumerate(zip(cka.tolist(), ckb.tolist())) if (k1, k2) in rmap]
        sel = np.array(sel, np.int64)
        self.ea, self.eb = ca[sel], cb[sel]
        self.epiece = cpid[cfi[sel]] if len(sel) else np.zeros(0, np.int64)
        rface = np.array([rmap[(k1, k2)] for k1, k2 in zip(cka[sel].tolist(), ckb[sel].tolist())], np.int64)
        # per shared vertex: the non-carriageway inputs touching it
        vk = np.concatenate([cka[sel], ckb[sel]])
        vxy = np.concatenate([self.ea, self.eb])
        vin = [rinp[i] for i in rface] * 2
        vfw = [rfw[i] for i in rface] * 2
        uk, first = np.unique(vk, return_index=True)
        xy = vxy[first]
        elig = {k: True for k in uk.tolist()}
        foot = {k: False for k in uk.tolist()}
        for k, i, w in zip(vk.tolist(), vin, vfw):
            if i not in KERB_ELIGIBLE_INPUTS:
                elig[k] = False
            if w:
                foot[k] = True
        if len(uk):
            zc, zr = f.sample_c(xy[:, 0], xy[:, 1]), f.sample_r(xy[:, 0], xy[:, 1])
            obs = f.observed_both(xy[:, 0], xy[:, 1])
        else:
            zc = zr = np.zeros(0)
            obs = np.zeros(0, bool)
        d = zr - zc
        el = np.array([elig[k] for k in uk.tolist()], bool)
        fw = np.array([foot[k] for k in uk.tolist()], bool)    # a non-carriageway wegdeel = walkable-only footway
        # ONE decision per connected shared C|R boundary component (DESIGN_M3T3 K3'): the exact gate makes flat
        # surfaces sharing an edge at 0 < |dz| <= T (50 mm) one surface, so a kerb can neither be lower than T + 1 mm
        # nor taper to zero along a shared edge; every component is all-kerb (h >= gate_min) or all-flush.
        comp = _components(uk, cka[sel], ckb[sel])
        vote_k = el & obs & (d >= self.hmin) & (d <= self.hmax)
        vote_f = el & obs & (np.abs(d) < self.hmin)
        nc = int(comp.max()) + 1 if len(comp) else 0
        nk, nf = np.bincount(comp, vote_k, nc), np.bincount(comp, vote_f, nc)
        nfoot, nobs = np.bincount(comp, fw, nc), np.bincount(comp, el & obs, nc)
        ckerb = (nk > nf) & (nk > 0)
        cinf = ~ckerb & (nobs == 0) & (nfoot > 0)             # no DTM support at all on a footway edge: inferred kerb
        med = np.full(nc, self.hdef)
        for c in np.flatnonzero(ckerb):
            med[c] = float(np.median(d[(comp == c) & vote_k]))
        kerb_v = (ckerb | cinf)[comp]
        exact = kerb_v & vote_k & (d >= self.gate_min)        # observed height used as is
        raised = kerb_v & vote_k & (d < self.gate_min)        # observed 40-50 mm: raised to the gate minimum
        h = np.where(exact, d, np.where(raised, self.gate_min, np.maximum(med[comp], self.gate_min)))
        self.kind = np.where(exact, 2, np.where(kerb_v, 1, 0))     # 2 observed kerb height, 1 inferred/raised, 0 flush
        # target step s per vertex (h on kerb components, 0 flush) realised by LOWERING ONLY (never raising: the
        # per-cell clearance upper bounds used by the deck clamp stay valid): the higher side comes down. A blend
        # field tapers each side's correction to 0 over kerb_blend_mm from the shared boundary (no steep slivers).
        s_t = np.where(kerb_v, h, 0.0)
        dC = np.minimum(0.0, (zr - s_t) - zc)                   # carriageway too high for the target step
        dR = np.minimum(0.0, (zc + s_t) - zr)                   # rest too high (flush, or step above the target)
        L = P.get("kerb_blend_mm", 1000) / 1000.0
        f.c_offset = _Blend(self.ea, self.eb, uk, cka[sel], ckb[sel], dC, L) if (dC < 0).any() else None
        f.r_offset = _Blend(self.ea, self.eb, uk, cka[sel], ckb[sel], dR, L) if (dR < 0).any() else None
        lo = float(min(dC.min(initial=0.0), dR.min(initial=0.0)))
        f._tmin = f._tmin + lo                                  # lower bounds stay rigorous (upper unchanged)
        self.blocked = self._blocked(L0, P)
        self.vkind = dict(zip(uk.tolist(), self.kind.tolist()))
        self.stats = {"version": KERBS_VERSION, "shared_vertices": int(len(uk)), "shared_edges": int(len(sel)),
                      "components": nc, "components_kerb_observed": int(ckerb.sum()),
                      "components_kerb_inferred": int(cinf.sum()),
                      "kerb_min_mm": int(round(self.hmin * 1000)), "kerb_max_mm": int(round(self.hmax * 1000)),
                      "kerb_gate_min_mm": int(round(self.gate_min * 1000)), "kerb_default_mm": int(round(self.hdef * 1000)),
                      "vertices_kerb_observed_height": int(exact.sum()), "vertices_kerb_raised_to_gate_min": int(raised.sum()),
                      "vertices_kerb_inferred_height": int((kerb_v & ~exact & ~raised).sum()),
                      "vertices_flush": int((~kerb_v).sum()),
                      "vertices_flush_observed_kerb_vote": int((~kerb_v & vote_k).sum()),
                      "vertices_kerb_observed_flush_vote": int((kerb_v & vote_f).sum()),
                      "vertices_out_of_range_observed": int((el & obs & ((d < -self.hmin) | (d > self.hmax))).sum()),
                      "observed_d_mm": _pct(d[obs & el]), "kerb_observed_h_mm": _pct(d[exact])}

    # ---- drape functions -------------------------------------------------------------------------------------------
    def z_c(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return _shore(self.sb, x, y, self.sb.field.sample_c(x, y))

    def z_r(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return _shore(self.sb, x, y, self.sb.field.sample_r(x, y))

    def _blocked(self, L0, P):
        """Shared edges whose midpoint lies within kerb_wall_clear_mm of a building / pier outline: no kerb face there
        (the exact gate makes same-facing steep faces closer than T one surface; the facade closes the step)."""
        if not len(self.ea):
            return np.zeros(0, bool)
        walls = [shapely.boundary(p.geom) for p in L0 if p.inp in ("bgt_pand", "bgt_overbruggingsdeel")]
        if not walls:
            return np.zeros(len(self.ea), bool)
        u = shapely.union_all(np.array(walls, dtype=object))
        shapely.prepare(u)
        segs = shapely.linestrings(np.stack([self.ea, self.eb], axis=1))
        return shapely.dwithin(u, segs, P.get("kerb_wall_clear_mm", 60) / 1000.0)

    def drape_fn(self, p):
        return self.z_c if (p is not None and is_carriage_piece(p)) else self.z_r

    # ---- kerb walls ------------------------------------------------------------------------------------------------
    def walls(self):
        """-> [(carriage piece, verts, tris, stats)] one vertical kerb mesh per carriageway piece (faces the road)."""
        out = []
        if not len(self.ea):
            return out
        a, b = self.ea, self.eb
        za_c, zb_c = self.z_c(a[:, 0], a[:, 1]), self.z_c(b[:, 0], b[:, 1])
        za_r, zb_r = self.z_r(a[:, 0], a[:, 1]), self.z_r(b[:, 0], b[:, 1])
        ka, kb = _keys(a[:, 0], a[:, 1]), _keys(b[:, 0], b[:, 1])
        kva = np.array([self.vkind.get(k, 0) for k in ka.tolist()])
        kvb = np.array([self.vkind.get(k, 0) for k in kb.tolist()])
        ha, hb = za_r - za_c, zb_r - zb_c
        keep = (np.maximum(ha, hb) > 1e-3) & (np.minimum(ha, hb) > -1e-6) & ~self.blocked
        for pi in np.unique(self.epiece[keep]).tolist():
            m = np.flatnonzero(keep & (self.epiece == pi))
            V, T = [], []
            for n, e in enumerate(m.tolist()):
                base = 4 * n
                V += [(a[e, 0], a[e, 1], za_c[e]), (b[e, 0], b[e, 1], zb_c[e]), (b[e, 0], b[e, 1], zb_r[e]),
                      (a[e, 0], a[e, 1], za_r[e])]
                if hb[e] > 1e-4:
                    T.append((base + 0, base + 2, base + 1))      # (A_lo, B_hi, B_lo): normal to the LEFT = road side
                if ha[e] > 1e-4:
                    T.append((base + 0, base + 3, base + 2))      # (A_lo, A_hi, B_hi)
            if not T:
                continue
            V = np.array(V, np.float64)
            T = np.array(T, np.int64)
            used = np.unique(T)
            remap = -np.ones(len(V), np.int64)
            remap[used] = np.arange(len(used))
            L = np.hypot(*(b[m] - a[m]).T)
            ko = (kva[m] == 2) & (kvb[m] == 2)
            ki = ~ko
            hh = np.maximum(ha[m], hb[m])
            st = {"kerb_length_mm": int(round(L.sum() * 1000)), "kerb_observed_length_mm": int(round(L[ko].sum() * 1000)),
                  "kerb_inferred_length_mm": int(round(L[ki].sum() * 1000)),
                  "kerb_h_p50_mm": int(round(float(np.median(hh)) * 1000)), "kerb_h_max_mm": int(round(float(hh.max()) * 1000)),
                  "kerb_height_observed": int(not ki.any())}
            out.append((self.cpieces[pi], V[used], remap[T], st))
        return out


def _pct(v):
    v = np.asarray(v, float) * 1000.0
    if not len(v):
        return None
    return {"n": int(len(v)), "p25": int(round(float(np.percentile(v, 25)))), "p50": int(round(float(np.median(v)))),
            "p75": int(round(float(np.percentile(v, 75)))), "p95": int(round(float(np.percentile(v, 95))))}


def emit(sb, dtm_prov):
    """Add the kerb features (class kerb) of a scene whose ground is a KerbTinField; returns stats or None."""
    from .scene import combine_prov
    from ..observations import meet
    k = getattr(sb, "_kerbs", None)
    if k is None:
        return None
    total = {"features": 0, "length_mm": 0, "observed_length_mm": 0, "inferred_length_mm": 0}     # canonical: ints
    for p, v, t, st in k.walls():
        hk = Kind.OBSERVED if st["kerb_height_observed"] else Kind.INFERRED
        asr = (("footprint", Kind.INFERRED), ("height", hk), ("surface", Kind.INFERRED))
        steps = ("kerb-dtm@1",) + (() if st["kerb_height_observed"] else ("kerb-default-height@1",))
        attrs = {"level": 0, "bgt_level": 0, "material": "kerb_stone", "collision": "physical", "z_rule": "kerb_domains",
                 "kerb_rule": KERBS_VERSION, **st}
        sb._add(p.inp, p.rec.key + "#kerb", "kerb", meet(x for _, x in asr), v, t, attrs,
                combine_prov(sb.prov(p.inp, p.rec), [dtm_prov], steps), assertions=asr)
        total["features"] += 1
        total["length_mm"] += st["kerb_length_mm"]
        total["observed_length_mm"] += st["kerb_observed_length_mm"]
        total["inferred_length_mm"] += st["kerb_inferred_length_mm"]
    sb.report["kerbs"] = dict(k.stats, **total)
    return sb.report["kerbs"]


def setup(sb):
    """After partition + ground: build the per-vertex kerb decisions when the ground is a KerbTinField."""
    from .terrain_adaptive import KerbTinField
    sb._kerbs = Kerbs(sb) if isinstance(sb.field, KerbTinField) else None
    return sb._kerbs


def drape_fn(sb, p):
    k = getattr(sb, "_kerbs", None)
    return sb.ground_z if k is None else k.drape_fn(p)
