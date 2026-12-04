"""M3-T3 / M3-K: walkable-only surface class and kerbs (design: compiler/real/DESIGN_M3T3.md sections 2 and M3-K;
decision P).

Class: with params.walkable_class, BGT wegdeel footways / cycle paths / stairs (functie voetpad, voetpad op trap,
fietspad, voetgangersgebied, ruiterpad) and NVDB Gangveg / Fortau / Trapp / Gang- og sykkelveg / Sykkelveg are emitted
as class "footway" (walkable, NOT drivable); carriageways (rijbaan*, parkeervlak, OV-baan, woonerf, NVDB car roles) stay
"road". Validators: road_road_steps applies to drivable pairs only; drivable|walkable joints are kerb joints.

Kerbs (Rotterdam, params.kerbs = "dtm", TIN ground; kerbs@2 = face-affine kerb band, DESIGN_M3T3 M3-K): the ground is
two TINs (terrain_adaptive.KerbTinField). The shared boundary between carriageway pieces (C) and draped
non-carriageway pieces (R) is split into connected components, merged into GROUPS when their rest-side bands overlap.
ONE decision per group (the exact gate makes flat surfaces sharing an edge at 0 < |dz| <= T = 50 mm one surface, so a
kerb can be neither lower than kerb_gate_min = T + 1 mm nor taper along a shared edge):
  kerb      observed kerb votes (both domains observed within kerb_obs_reach, d = G_R - G_C in [kerb_min, kerb_max],
            kerb-eligible rest pieces) outnumber observed flush votes (|d| < kerb_min): h_g = median observed d, raised
            to kerb_gate_min. The assigned height is INFERRED (REV-2 / M3-R-04): a group median of fitted TIN
            evaluations, possibly floored, applied to every edge of the group including edges with no local observed
            step. What was measured is recorded separately, per kerb feature: kerb_observed_length_mm (edge length
            whose two end vertices are both observed kerb votes), kerb_observed_support_permille (that share of the
            length), kerb_group_has_observed_steps and kerb_height_floored (median < kerb_gate_min, so the exported
            height is the gate floor, not the fitted value);
  kerb (INFERRED) no observed vertex in the group and it touches a footway: h_g = kerb_default;
  flush     otherwise: h_g = 0.
Surfaces (ONE rule, every draped face stays affine within kerb_band of a kerb line): carriageway = G_C (unchanged); rest
within kerb_band of its group's chain = G_C + h_g (the G_C TIN edges are noded there, so every such face lies in one G_C
triangle); kerb_band .. kerb_band + kerb_blend: linear blend to G_R; beyond: G_R. Kerb walls (class "kerb", vertical,
collision = physical) close every remaining shared edge of a kerb group from the carriageway's draped edge to the rest
piece's draped edge (height h_g exactly; both evaluated by the SAME drape functions, shared vertices exact)."""
from __future__ import annotations

import numpy as np
import shapely

from . import meshing
from ..observations import Kind

KERBS_VERSION = "kerbs@2"
STEP_EVIDENCE = {
    "kerb-dtm": "PRESERVES",          # kerb wall between the two domain TINs' heights, both fitted to observed nodes
    "kerb-default-height": "INFERS",  # rest side lifted by the declared default (no DTM support on both sides)
    "kerb-flush-weld": "INFERS",      # rest-side boundary vertex set to the carriageway height (one height)
    "kerb-band": "INFERS",            # M3-K: rest within kerb_band follows the carriageway TIN + one height per group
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


def band_widths(P: dict) -> tuple:
    """(B, L) in metres: pure band (rest = G_C + h) and linear blend to G_R beyond it (DESIGN_M3T3 M3-K)."""
    return P.get("kerb_band_mm", 250) / 1000.0, P.get("kerb_blend_mm", 750) / 1000.0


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


def _merge_pairs(n, pairs):
    """Union-find over n items with the given (i, j) pairs -> dense labels (lowest member first)."""
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j in pairs:
        ri, rj = find(int(i)), find(int(j))
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)
    roots = np.array([find(i) for i in range(n)], np.int64)
    return np.unique(roots, return_inverse=True)[1] if n else roots


def shared_edges(sb, with_pand=False):
    """Shared C|R edges of the CURRENT level-0 pieces: (cpieces, ea, eb, a_key, b_key, piece index per edge,
    rest input per edge, rest-is-wegdeel per edge). A C boundary edge a->b coincides with an R edge b->a.
    with_pand (band chain at setup only): C|pand edges count too, because compose may release pand faces under decks to
    unowned ground after the setup (scene._plan_building_bands); such ground must lie in the band like any rest."""
    L0 = sb.levels.get(0, [])
    skip = tuple(i for i in DRAPED_SKIP if not (with_pand and i == "bgt_pand"))
    cpieces = [p for p in L0 if is_carriage_piece(p) and p.faces is not None and len(p.faces)]
    rpieces = [p for p in L0 if not is_carriage_piece(p) and p.inp not in skip and p.faces is not None]
    cf = [g for p in cpieces for g in p.faces]
    cpid = np.concatenate([np.full(len(p.faces), i) for i, p in enumerate(cpieces)]) if cpieces else \
        np.zeros(0, np.int64)
    un = list(sb.unowned.get(0, []))
    rf = [g for p in rpieces for g in p.faces] + un
    rinp = [p.inp for p in rpieces for _ in p.faces] + ["unowned"] * len(un)
    rfw = [p.inp == "bgt_wegdeel" for p in rpieces for _ in p.faces] + [False] * len(un)
    ca, cb, cka, ckb, cfi = _ring_edges(cf)
    ra, rb, rka, rkb, rfi = _ring_edges(rf)
    rmap = {}
    for k1, k2, fi in zip(rka.tolist(), rkb.tolist(), rfi.tolist()):
        rmap.setdefault((k2, k1), fi)
    sel = np.array([n for n, (k1, k2) in enumerate(zip(cka.tolist(), ckb.tolist())) if (k1, k2) in rmap], np.int64)
    rface = np.array([rmap[(k1, k2)] for k1, k2 in zip(cka[sel].tolist(), ckb[sel].tolist())], np.int64)
    epiece = cpid[cfi[sel]] if len(sel) else np.zeros(0, np.int64)
    return (cpieces, ca[sel], cb[sel], cka[sel], ckb[sel], epiece, [rinp[i] for i in rface.tolist()],
            [rfw[i] for i in rface.tolist()])


def _segments(a, b):
    return shapely.linestrings(np.stack([a, b], axis=1)) if len(a) else np.zeros(0, dtype=object)


class _Blend:
    """LEGACY kerbs@1 (kept for test_m3t3 and the M3-K fail-first test; not used by kerbs@2). Lowering field: at a point p, the value interpolated along the nearest shared edge (per-vertex values delta,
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


def _dilate_box(m, r):
    """Square dilation of a boolean raster by r cells (summed-area table; exact, no wrap)."""
    cs = np.zeros((m.shape[0] + 1, m.shape[1] + 1), np.int32)
    cs[1:, 1:] = np.cumsum(np.cumsum(m, 0, dtype=np.int32), 1, dtype=np.int32)
    ny, nx = m.shape
    j, i = np.arange(ny), np.arange(nx)
    j0, j1 = np.clip(j - r, 0, ny), np.clip(j + r + 1, 0, ny)
    i0, i1 = np.clip(i - r, 0, nx), np.clip(i + r + 1, 0, nx)
    return (cs[j1][:, i1] - cs[j0][:, i1] - cs[j1][:, i0] + cs[j0][:, i0]) > 0


def _samples(a, b, step):
    """Points every <= step along each segment (both ends included) and the segment index of each point."""
    L = np.hypot(*(b - a).T)
    n = np.maximum(1, np.ceil(L / step).astype(np.int64))
    t = np.concatenate([np.arange(k + 1) / k for k in n.tolist()])
    s = np.repeat(np.arange(len(a)), n + 1)
    return a[s] + t[:, None] * (b[s] - a[s]), s


class BandRaster:
    """Conservative raster (cell g, aligned with the field grid) of each component's rest-side band: a cell is marked
    if it MAY lie within D = B + L of the component's chain (samples every g / 2, dilated by ceil((D + g) / g) + 1
    cells), minus cells lying entirely inside the carriageway. Over-marking only merges more groups and widens the
    cell bounds (both safe); it never decides a surface value."""

    def __init__(self, a, b, ecomp, nc, x0, y0, D, cunion, g=0.5):
        self.g, self.nc = g, nc
        P, s = _samples(a, b, g / 2)
        self.r = int(np.ceil((D + g) / g)) + 1
        pad = self.r + 2
        self.x0 = x0 + (np.floor((P[:, 0].min() - x0) / g) - pad) * g
        self.y0 = y0 + (np.floor((P[:, 1].min() - y0) / g) - pad) * g
        self.i = np.floor((P[:, 0] - self.x0) / g).astype(np.int64)
        self.j = np.floor((P[:, 1] - self.y0) / g).astype(np.int64)
        self.shape = (int(self.j.max()) + pad + 1, int(self.i.max()) + pad + 1)
        self.pc = ecomp[s]
        ny, nx = self.shape
        deep = shapely.buffer(cunion, -0.75 * g) if not cunion.is_empty else cunion       # half-diagonal 0.354 g
        self.deep = np.zeros(self.shape, bool)
        if not deep.is_empty:
            shapely.prepare(deep)
            J, I = np.mgrid[0:ny, 0:nx]
            self.deep = shapely.contains_xy(deep, self.x0 + (I + 0.5) * g, self.y0 + (J + 0.5) * g)
        order = np.argsort(self.pc, kind="stable")
        self.bounds = np.searchsorted(self.pc[order], np.arange(nc + 1))
        self.order = order

    def windows(self):
        """-> per component c: (j0, i0, mask) of its marked cells (window = its samples' box +- r)."""
        r = self.r
        for c in range(self.nc):
            k = self.order[self.bounds[c]:self.bounds[c + 1]]
            if not len(k):
                yield c, 0, 0, np.zeros((0, 0), bool)
                continue
            j0, i0 = int(self.j[k].min()) - r, int(self.i[k].min()) - r
            m = np.zeros((int(self.j[k].max()) + r + 1 - j0, int(self.i[k].max()) + r + 1 - i0), bool)
            m[self.j[k] - j0, self.i[k] - i0] = True
            m = _dilate_box(m, r) & ~self.deep[j0:j0 + m.shape[0], i0:i0 + m.shape[1]]
            yield c, j0, i0, m

    def overlap_pairs(self, masks):
        """Component pairs whose marked cells share a cell."""
        owner = np.full(self.shape, -1, np.int64)
        pairs = set()
        for c, j0, i0, m in masks:
            if not m.size:
                continue
            w = owner[j0:j0 + m.shape[0], i0:i0 + m.shape[1]]
            prev = np.unique(w[m & (w >= 0)])
            pairs.update((int(p), c) for p in prev.tolist())
            w[m] = c
        return sorted(pairs)


class BandField:
    """kerbs@2 rest-side field (DESIGN_M3T3 M3-K K3'): at a point within B of the nearest shared edge (group g):
    G_C + h_g (exact branch); B .. B + L: linear blend to G_R; beyond: G_R. Groups never overlap within B + L (merged)."""

    def __init__(self, tin_c, tin_r, a, b, seg_group, h, B, L):
        self.tin_c, self.tin_r, self.h, self.B, self.L = tin_c, tin_r, np.asarray(h, np.float64), B, L
        self.seg_group = np.asarray(seg_group, np.int64)
        segs = _segments(a, b)
        self.tree = shapely.STRtree(segs) if len(segs) else None
        self._mask_init(np.asarray(a, np.float64), np.asarray(b, np.float64))

    MASK_CELL = 0.5                     # m: conservative prefilter raster (performance only; never decides a value)
    CHUNK = 262144

    def _mask_init(self, a, b):
        """Boolean raster of cells that may lie within B + L of a segment: samples every MASK_CELL / 2 along each
        segment, dilated by ceil((B + L + MASK_CELL) / MASK_CELL) + 1 cells. A point outside it is farther than B + L
        from every segment (the nearest query would return nothing), so skipping it changes no value."""
        self.mask = None
        if not len(a):
            return
        g = self.MASK_CELL
        r = int(np.ceil((self.B + self.L + g) / g)) + 1
        L = np.hypot(*(b - a).T)
        n = np.maximum(1, np.ceil(L / (g / 2)).astype(np.int64))
        t = np.concatenate([np.arange(k + 1) / k for k in n.tolist()])
        s = np.repeat(np.arange(len(a)), n + 1)
        P = a[s] + t[:, None] * (b[s] - a[s])
        self.mx0, self.my0 = float(P[:, 0].min()) - (r + 1) * g, float(P[:, 1].min()) - (r + 1) * g
        i = np.floor((P[:, 0] - self.mx0) / g).astype(np.int64)
        j = np.floor((P[:, 1] - self.my0) / g).astype(np.int64)
        m = np.zeros((int(j.max()) + r + 2, int(i.max()) + r + 2), bool)
        m[j, i] = True
        cs = np.cumsum(np.cumsum(np.pad(m, ((1, 0), (1, 0))).astype(np.int32), 0), 1)    # box dilation via sums
        ny, nx = m.shape
        J, I = np.mgrid[0:ny, 0:nx]
        j0, j1 = np.clip(J - r, 0, ny), np.clip(J + r + 1, 0, ny)
        i0, i1 = np.clip(I - r, 0, nx), np.clip(I + r + 1, 0, nx)
        self.mask = (cs[j1, i1] - cs[j0, i1] - cs[j1, i0] + cs[j0, i0]) > 0

    def _near(self, x, y):
        if self.mask is None:
            return np.zeros(len(x), bool)
        g = self.MASK_CELL
        i = np.floor((x - self.mx0) / g).astype(np.int64)
        j = np.floor((y - self.my0) / g).astype(np.int64)
        ok = (i >= 0) & (j >= 0) & (i < self.mask.shape[1]) & (j < self.mask.shape[0])
        out = np.zeros(len(x), bool)
        out[ok] = self.mask[j[ok], i[ok]]
        return out

    def __call__(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        shp = x.shape
        x, y = x.ravel(), y.ravel()
        z = np.asarray(self.tin_r.sample(x, y), np.float64).ravel().copy()
        if self.tree is None or not len(x):
            return z.reshape(shp)
        cand = np.flatnonzero(self._near(x, y))
        for c0 in range(0, len(cand), self.CHUNK):
            self._apply(x, y, z, cand[c0:c0 + self.CHUNK])
        return z.reshape(shp)

    def _apply(self, x, y, z, idx):
        (pj, ei), dist = self.tree.query_nearest(shapely.points(np.column_stack([x[idx], y[idx]])),
                                                  max_distance=self.B + self.L, return_distance=True, all_matches=False)
        pi = idx[pj]
        if len(pi):
            hg = self.h[self.seg_group[ei]]
            zc = np.asarray(self.tin_c.sample(x[pi], y[pi]), np.float64).ravel()
            pure = dist <= self.B
            w = np.clip(1.0 - (dist - self.B) / self.L, 0.0, 1.0) if self.L > 0 else np.zeros(len(pi))
            zr = z[pi]
            z[pi] = np.where(pure, zc + hg, zr + w * (zc + hg - zr))     # exact branch: flush => bit-identical G_C


def wall_mesh(a, b, za_c, zb_c, za_r, zb_r):
    """Vertical kerb quads on directed carriageway edges a->b (carriageway on the LEFT): verts, tris facing the road.
    A triangle is emitted only where its rising side is > 0.1 mm (no degenerate faces)."""
    ha, hb = za_r - za_c, zb_r - zb_c
    V, T = [], []
    for n in range(len(a)):
        base = 4 * n
        V += [(a[n, 0], a[n, 1], za_c[n]), (b[n, 0], b[n, 1], zb_c[n]), (b[n, 0], b[n, 1], zb_r[n]),
              (a[n, 0], a[n, 1], za_r[n])]
        if hb[n] > 1e-4:
            T.append((base + 0, base + 2, base + 1))      # (A_lo, B_hi, B_lo): normal to the LEFT = road side
        if ha[n] > 1e-4:
            T.append((base + 0, base + 3, base + 2))      # (A_lo, A_hi, B_hi)
    if not T:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    V = np.array(V, np.float64)
    T = np.array(T, np.int64)
    used = np.unique(T)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[T]


def _shore(sb, x, y, z):
    sh = getattr(sb, "_shore", None)
    if sh is not None and len(sh):
        on = np.isin(_keys(x, y), sh)
        z = np.where(on, np.maximum(z, sb._shore_z), z)
    return z


class Kerbs:
    """Per-scene kerb decisions (built once after the level-0 partition and the ground, BEFORE the decks)."""

    def __init__(self, sb):
        self.sb = sb
        P = sb.P
        f = sb.field
        self.hmin, self.hmax = P.get("kerb_min_mm", 40) / 1000.0, P.get("kerb_max_mm", 250) / 1000.0
        self.hdef = P.get("kerb_default_mm", 83) / 1000.0
        self.gate_min = P.get("kerb_gate_min_mm", 51) / 1000.0     # exact gate T + 1 mm (EDGE-1 pier-gap precedent)
        self.B, self.L = band_widths(P)
        cpieces, ea, eb, cka, ckb, _, rin, rfw = shared_edges(sb, with_pand=True)   # pand: no votes (ineligible)
        vk = np.concatenate([cka, ckb])
        vxy = np.concatenate([ea, eb])
        uk, first = np.unique(vk, return_index=True)
        xy = vxy[first]
        elig = {k: True for k in uk.tolist()}
        foot = {k: False for k in uk.tolist()}
        for k, i, w in zip(vk.tolist(), rin * 2, rfw * 2):
            if i not in KERB_ELIGIBLE_INPUTS:
                elig[k] = False
            if w:
                foot[k] = True
        if len(uk):     # raw domain TINs (the band field is not installed yet)
            zc, zr = f.tin_c.sample(xy[:, 0], xy[:, 1]), f.tin_r.sample(xy[:, 0], xy[:, 1])
            obs = f.observed_both(xy[:, 0], xy[:, 1])
        else:
            zc = zr = np.zeros(0)
            obs = np.zeros(0, bool)
        d = zr - zc
        el = np.array([elig[k] for k in uk.tolist()], bool)
        fw = np.array([foot[k] for k in uk.tolist()], bool)    # a non-carriageway wegdeel = walkable-only footway
        comp = _components(uk, cka, ckb)
        nc = int(comp.max()) + 1 if len(comp) else 0
        ecomp = comp[np.searchsorted(uk, cka)] if len(cka) else np.zeros(0, np.int64)
        # groups: components whose rest-side bands (B + L) overlap get ONE decision (no two groups act at one point)
        cunion = shapely.union_all(np.array([p.geom for p in cpieces], dtype=object)) if cpieces else shapely.Polygon()
        segs = _segments(ea, eb)
        masks = []
        if nc:
            ras = BandRaster(ea, eb, ecomp, nc, f.x0, f.y0, self.B + self.L, cunion)
            masks = list(ras.windows())
        pairs = ras.overlap_pairs(masks) if nc > 1 else []
        cgroup = _merge_pairs(nc, pairs)
        group = cgroup[comp] if len(comp) else comp
        ng = int(cgroup.max()) + 1 if nc else 0
        vote_k = el & obs & (d >= self.hmin) & (d <= self.hmax)
        vote_f = el & obs & (np.abs(d) < self.hmin)
        nk, nf = np.bincount(group, vote_k, ng), np.bincount(group, vote_f, ng)
        nfoot, nobs = np.bincount(group, fw, ng), np.bincount(group, el & obs, ng)
        gkerb = (nk > nf) & (nk > 0)
        ginf = ~gkerb & (nobs == 0) & (nfoot > 0)             # no DTM support at all on a footway edge: inferred kerb
        # groups near an elevated outline (deck landings / ramps) are flush: decks land on ONE level-0 height (M3-K)
        gdeck = self._near_decks(sb, segs, cgroup[ecomp] if len(ecomp) else np.zeros(0, np.int64), ng)
        self.groups_deck_flush = int((gdeck & (gkerb | ginf)).sum())
        gkerb, ginf = gkerb & ~gdeck, ginf & ~gdeck
        h = np.zeros(ng)
        self.gfloored = np.zeros(ng, bool)
        for g in np.flatnonzero(gkerb):
            med = float(np.median(d[(group == g) & vote_k]))
            self.gfloored[g] = med < self.gate_min
            h[g] = max(self.gate_min, med)
        h[ginf] = max(self.gate_min, self.hdef)
        self.h, self.gkerb, self.ginf = h, gkerb, ginf
        self.vgroup = dict(zip(uk.tolist(), group.tolist()))
        self.vobs_kerb = dict(zip(uk.tolist(), vote_k.tolist()))
        # band field: nearest chain edge (all shared edges of the partition) -> its group
        self.band = BandField(f.tin_c, f.tin_r, ea, eb, cgroup[ecomp] if len(ecomp) else np.zeros(0, np.int64), h,
                              self.B, self.L)
        f.r_fn = self.band
        self._bounds(f, masks, ras.g if nc else 0.5, ras.x0 if nc else 0.0, ras.y0 if nc else 0.0, cgroup)
        kv = h[group] > 0 if len(group) else np.zeros(0, bool)
        err = (h[group] - d)[kv & vote_k] if len(group) else np.zeros(0)
        self.stats = {"version": KERBS_VERSION, "shared_vertices": int(len(uk)), "shared_edges": int(len(cka)),
                      "components": nc, "groups": ng, "groups_kerb_observed": int(gkerb.sum()),
                      "groups_kerb_inferred": int(ginf.sum()), "groups_flush": int(ng - gkerb.sum() - ginf.sum()),
                      "groups_flush_near_deck": self.groups_deck_flush,
                      "kerb_deck_clear_mm": int(sb.P.get("kerb_deck_clear_mm", 15000)),
                      "kerb_band_mm": int(round(self.B * 1000)), "kerb_blend_mm": int(round(self.L * 1000)),
                      "kerb_min_mm": int(round(self.hmin * 1000)), "kerb_max_mm": int(round(self.hmax * 1000)),
                      "kerb_gate_min_mm": int(round(self.gate_min * 1000)), "kerb_default_mm": int(round(self.hdef * 1000)),
                      "group_h_mm": _pct(h[gkerb]), "vertices_kerb": int(kv.sum()), "vertices_flush": int((~kv).sum()),
                      "vertices_kerb_observed_kerb_vote": int((kv & vote_k).sum()),
                      "vertices_flush_observed_kerb_vote": int((~kv & vote_k).sum()),
                      "vertices_kerb_observed_flush_vote": int((kv & vote_f).sum()),
                      "vertices_out_of_range_observed": int((el & obs & ((d < -self.hmin) | (d > self.hmax))).sum()),
                      "observed_d_mm": _pct(d[obs & el]), "kerb_observed_d_mm": _pct(d[kv & vote_k]),
                      "kerb_model_minus_observed_mm": _pct(err)}

    @staticmethod
    def _near_decks(sb, segs, seg_group, ng):
        """Groups with a shared edge within kerb_deck_clear_mm of an elevated (level >= 1) source outline."""
        out = np.zeros(ng, bool)
        polys = [shapely.make_valid(c[3]) for L, cs in sorted(getattr(sb, "elev_cands", {}).items()) for c in cs]
        if not polys or not len(segs):
            return out
        u = shapely.union_all(np.array(polys, dtype=object))
        shapely.prepare(u)
        near = shapely.dwithin(u, segs, sb.P.get("kerb_deck_clear_mm", 15000) / 1000.0)
        out[np.unique(seg_group[near])] = True
        return out

    def _bounds(self, f, masks, g, rx0, ry0, cgroup):
        """Per 2 m cell: the band surface is a convex combination of G_R and G_C + h_g, so max/min with the G_C cell
        extrema + h_g on every cell the group's (conservative) band raster meets keeps the bounds exact majorants /
        minorants. The raster is aligned with the field grid (cell / g is an integer), so every raster cell lies in one
        field cell."""
        if not len(masks):
            return
        tc = f.tin_c
        nyc, nxc = f._tmax.shape
        k = int(round(f.cell / g))
        ox, oy = int(round((rx0 - f.x0) / g)), int(round((ry0 - f.y0) / g))
        tmax, tmin = f._tmax.copy(), f._tmin.copy()
        for c, j0, i0, m in masks:
            if not m.size:
                continue
            jj, ii = np.nonzero(m)
            cj = np.clip((jj + j0 + oy) // k, 0, nyc - 1)
            ci = np.clip((ii + i0 + ox) // k, 0, nxc - 1)
            cell = np.unique(cj * nxc + ci)
            cj, ci = cell // nxc, cell % nxc
            hg = self.h[cgroup[c]]
            tmax[cj, ci] = np.maximum(tmax[cj, ci], tc._tmax[cj, ci] + hg)
            tmin[cj, ci] = np.minimum(tmin[cj, ci], tc._tmin[cj, ci] + hg)
        tmax, tmin = tmax.ravel(), tmin.ravel()
        f._tmax, f._tmin = tmax.reshape(nyc, nxc), tmin.reshape(nyc, nxc)
        for a in ("_cellmax", "_cm", "_cmin"):        # lazily cached views of the bounds
            if hasattr(f, a):
                setattr(f, a, None)

    # ---- drape functions -------------------------------------------------------------------------------------------
    def z_c(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return _shore(self.sb, x, y, self.sb.field.sample_c(x, y))

    def z_r(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return _shore(self.sb, x, y, self.sb.field.sample_r(x, y))

    def drape_fn(self, p):
        return self.z_c if (p is not None and is_carriage_piece(p)) else self.z_r

    @staticmethod
    def _blocked(L0, P, a, b):
        """Shared edges within kerb_wall_clear_mm of a building / pier outline: no kerb face there (the exact gate
        makes same-facing steep faces closer than T one surface; the facade closes the step)."""
        if not len(a):
            return np.zeros(0, bool)
        walls = [shapely.boundary(p.geom) for p in L0 if p.inp in ("bgt_pand", "bgt_overbruggingsdeel")]
        if not walls:
            return np.zeros(len(a), bool)
        u = shapely.union_all(np.array(walls, dtype=object))
        shapely.prepare(u)
        return shapely.dwithin(u, _segments(a, b), P.get("kerb_wall_clear_mm", 60) / 1000.0)

    # ---- kerb walls ------------------------------------------------------------------------------------------------
    def walls(self):
        """-> [(carriage piece, verts, tris, stats)] one vertical kerb mesh per carriageway piece (faces the road), on
        the shared edges of the FINAL pieces (faces dropped under at-grade decks carry no wall)."""
        out = []
        cpieces, a, b, ka, kb, epiece, _, _ = shared_edges(self.sb)
        if not len(a):
            return out
        za_c, zb_c = self.z_c(a[:, 0], a[:, 1]), self.z_c(b[:, 0], b[:, 1])
        za_r, zb_r = self.z_r(a[:, 0], a[:, 1]), self.z_r(b[:, 0], b[:, 1])
        ga = np.array([self.vgroup.get(k, -1) for k in ka.tolist()])
        oa = np.array([self.vobs_kerb.get(k, False) for k in ka.tolist()])
        ob = np.array([self.vobs_kerb.get(k, False) for k in kb.tolist()])
        ha, hb = za_r - za_c, zb_r - zb_c
        blocked = self._blocked(self.sb.levels.get(0, []), self.sb.P, a, b)
        keep = (np.maximum(ha, hb) > 1e-3) & (np.minimum(ha, hb) > -1e-6) & ~blocked
        self.wall_stats = {"edges_blocked_by_building": int((blocked & (np.maximum(ha, hb) > 1e-3)).sum()),
                           "edges_not_in_setup": int((ga < 0).sum())}
        for pi in np.unique(epiece[keep]).tolist():
            m = np.flatnonzero(keep & (epiece == pi))
            V, T = wall_mesh(a[m], b[m], za_c[m], zb_c[m], za_r[m], zb_r[m])
            if not len(T):
                continue
            Lm = np.hypot(*(b[m] - a[m]).T)
            gm = ga[m]
            gobs = np.where(gm >= 0, self.gkerb[np.maximum(gm, 0)], False)       # group had observed DTM steps
            gfl = np.where(gm >= 0, self.gfloored[np.maximum(gm, 0)], False)    # exported height = gate floor
            ko = oa[m] & ob[m]                                                     # both ends observed kerb steps
            hh = np.maximum(ha[m], hb[m])
            st = {"kerb_length_mm": int(round(Lm.sum() * 1000)), "kerb_observed_length_mm": int(round(Lm[ko].sum() * 1000)),
                  "kerb_inferred_length_mm": int(round(Lm[~ko].sum() * 1000)),
                  "kerb_h_p50_mm": int(round(float(np.median(hh)) * 1000)), "kerb_h_max_mm": int(round(float(hh.max()) * 1000)),
                  "kerb_observed_support_permille": int(round(1000.0 * Lm[ko].sum() / max(Lm.sum(), 1e-9))),
                  "kerb_group_has_observed_steps": int(bool(gobs.all())),
                  "kerb_height_floored": int(bool(gfl.any()))}
            out.append((cpieces[pi], V, T, st))
        return out


def _pct(v):
    v = np.asarray(v, float) * 1000.0
    if not len(v):
        return None
    return {"n": int(len(v)), "p05": int(round(float(np.percentile(v, 5)))), "p25": int(round(float(np.percentile(v, 25)))),
            "p50": int(round(float(np.median(v)))), "p75": int(round(float(np.percentile(v, 75)))),
            "p95": int(round(float(np.percentile(v, 95))))}


def emit(sb, dtm_prov):
    """Add the kerb features (class kerb) of a scene whose ground is a KerbTinField; returns stats or None."""
    from .scene import combine_prov
    from ..observations import meet
    k = getattr(sb, "_kerbs", None)
    if k is None:
        return None
    total = {"features": 0, "length_mm": 0, "observed_length_mm": 0, "inferred_length_mm": 0,
             "features_group_observed_steps": 0}     # canonical: ints
    for p, v, t, st in k.walls():
        # The ASSIGNED height is never OBSERVED: group median of fitted TIN evaluations, maybe gate-floored, applied to
        # edges without local support. Observed support is the separate attrs kerb_observed_*.
        asr = (("footprint", Kind.INFERRED), ("height", Kind.INFERRED), ("surface", Kind.INFERRED))
        steps = ("kerb-dtm@1", "kerb-band@1") + (() if st["kerb_group_has_observed_steps"] else ("kerb-default-height@1",))
        attrs = {"level": 0, "bgt_level": 0, "material": "kerb_stone", "collision": "physical", "z_rule": "kerb_domains",
                 "kerb_rule": KERBS_VERSION, **st}
        sb._add(p.inp, p.rec.key + "#kerb", "kerb", meet(x for _, x in asr), v, t, attrs,
                combine_prov(sb.prov(p.inp, p.rec), [dtm_prov], steps), assertions=asr)
        total["features"] += 1
        total["features_group_observed_steps"] += st["kerb_group_has_observed_steps"]
        total["length_mm"] += st["kerb_length_mm"]
        total["observed_length_mm"] += st["kerb_observed_length_mm"]
        total["inferred_length_mm"] += st["kerb_inferred_length_mm"]
    sb.report["kerbs"] = dict(k.stats, **total, **getattr(k, "wall_stats", {}))
    return sb.report["kerbs"]


def setup(sb):
    """After the partition and the ground, BEFORE the decks: the kerb decisions and the rest-side band field (deck
    clamps and landings then see the final ground) when the ground is a KerbTinField."""
    from .terrain_adaptive import KerbTinField
    sb._kerbs = Kerbs(sb) if isinstance(sb.field, KerbTinField) else None
    return sb._kerbs


def drape_fn(sb, p):
    k = getattr(sb, "_kerbs", None)
    return sb.ground_z if k is None else k.drape_fn(p)
