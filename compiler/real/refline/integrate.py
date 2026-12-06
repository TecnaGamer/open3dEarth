"""REF-2: integrate reference-line groups into a scene's feature list (source CRS: RD+NAP / UTM33+NN2000).

ONE owner per configured deck/approach group (compiler/real/DESIGN_REF2.md): one Road (reference line + z(s, t) +
cross-section), one station set, one lateral fraction set. Deck top, approach tops, slab, fascias and abutment walls
are strips over the SAME node grid (landing step 0 by construction). Level-0 surfaces are cut by the group's contact
region C (top cells without a slab under them); the cut boundary vertices on the refline outer edge / end rows take
the piecewise-linear refline edge height (road-first conformance). Conflicts that this mechanism cannot own are
detected BEFORE any edit and the group is rejected (declared; it keeps its M2-c geometry).

Deterministic: no randomness, fixed iteration counts, sorted feature order, exact (non-snapped) overlays of
polygons whose shared vertices are bit-identical. Reports carry integers / strings only (canonical bytes)."""
from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass, field, replace as dc_replace

import numpy as np
import shapely

from ...observations import Kind, Provenance, Relation, meet
from ...ownership_exact import Policy
from .build import runs
from .core import Road

NON_CUTTABLE = ("building", "bridge_pier", "bank_wall", "tunnel_portal", "tunnel_road", "tunnel_bore",
                "bridge_abutment", "bridge_structure")
NO_CONFORM = ("water",)               # cut by the contact region, never conformed (the water level stays flat)
LINE_CLASSES = ("road_centerline",)
INFERRED3 = (("footprint", Kind.INFERRED), ("height", Kind.INFERRED), ("surface", Kind.INFERRED))


def is_banded(f) -> bool:
    """M2-c building part already planned under a deck (rule building_under_deck_band): re-planned under the refline
    underside instead of constraining it."""
    return f.cls == "building" and "building_split_parts" in f.attrs


def level_of(f) -> int:
    v = f.attrs.get("bgt_level", f.attrs.get("level", 0))
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def mm(x) -> int:
    return int(round(float(x) * 1000.0))


def _tri_normals_z(P):
    return (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])


class SurfaceIndex:
    """Height lookup over the non-vertical triangles of a feature set inside a plan box (barycentric, exact on each
    triangle). facing: +1 up-facing only, -1 down-facing only, 0 both."""

    def __init__(self, items, box, facing=1):
        x0, y0, x1, y1 = box
        Ps = []
        for V, T in items:
            if not len(T):
                continue
            P = V[np.asarray(T, np.int64)]
            nz = _tri_normals_z(P)
            k = (P[:, :, 0].max(1) >= x0) & (P[:, :, 0].min(1) <= x1) & (P[:, :, 1].max(1) >= y0) & \
                (P[:, :, 1].min(1) <= y1)
            k &= (nz > 1e-9) if facing > 0 else ((nz < -1e-9) if facing < 0 else (np.abs(nz) > 1e-9))
            if k.any():
                Ps.append(P[k])
        self.P = np.concatenate(Ps) if Ps else np.zeros((0, 3, 3))
        self.tree = shapely.STRtree(shapely.polygons(self.P[:, :, :2])) if len(self.P) else None

    def heights(self, xy):
        """-> (point index, z) pairs of every triangle containing each point."""
        xy = np.atleast_2d(np.asarray(xy, float))
        if self.tree is None or not len(xy):
            return np.zeros(0, np.int64), np.zeros(0)
        pi, ti = self.tree.query(shapely.points(xy), predicate="intersects")
        P = self.P[ti]
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        q = xy[pi]
        l1 = ((b[:, 1] - c[:, 1]) * (q[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (q[:, 1] - c[:, 1])) / d
        l2 = ((c[:, 1] - a[:, 1]) * (q[:, 0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (q[:, 1] - c[:, 1])) / d
        return pi, l1 * a[:, 2] + l2 * b[:, 2] + (1 - l1 - l2) * c[:, 2]

    def top(self, xy, zcap=None):
        """Highest surface at each point (NaN where none); with zcap only surfaces at or below zcap count."""
        xy = np.atleast_2d(np.asarray(xy, float))
        out = np.full(len(xy), np.nan)
        pi, z = self.heights(xy)
        if zcap is not None:
            k = z <= np.asarray(zcap, float)[pi]
            pi, z = pi[k], z[k]
        np.fmax.at(out, pi, z)
        return out

    def nearest_z(self, xy):
        """Height of the plane of the nearest triangle (for points on a triangle's border, up to rounding)."""
        xy = np.atleast_2d(np.asarray(xy, float))
        ti = self.tree.nearest(shapely.points(xy))
        P = self.P[ti]
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        l1 = ((b[:, 1] - c[:, 1]) * (xy[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (xy[:, 1] - c[:, 1])) / d
        l2 = ((c[:, 1] - a[:, 1]) * (xy[:, 0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (xy[:, 1] - c[:, 1])) / d
        return l1 * a[:, 2] + l2 * b[:, 2] + (1 - l1 - l2) * c[:, 2]

    def bottom(self, xy):
        xy = np.atleast_2d(np.asarray(xy, float))
        out = np.full(len(xy), np.nan)
        pi, z = self.heights(xy)
        np.fmin.at(out, pi, z)
        return out


@dataclass
class Site:
    """One configured group: the Road, which scene features it replaces, its piers, provenance and lane table."""
    site_id: str
    road: Road
    deck_level: int
    replace: set                      # (source_id, key) of the group's elevated features (removed, replaced)
    piers: set                        # (source_id, key) of the group's piers (re-planned to the refline underside)
    prov: Provenance                  # primary provenance (plan source) + contributors
    attrs: dict = field(default_factory=dict)
    lanes: list = field(default_factory=list)       # lane table (semantic): [{s0, s1, lanes: [...]}]
    stats: dict = field(default_factory=dict)       # integer-only per-property provenance / observation stats
    source_id: str = ""


@dataclass
class Params:
    ds_max: float = 2.0
    max_dt: float = 2.0
    gap_m: float = 0.20               # slab underside clearance above whatever is below it
    slab_max_m: float = 1.0
    slab_min_m: float = 0.05
    deck_sep_m: float = 1.5           # min vertical separation from a non-group deck overlapping in plan
    prism_overlap_m2: float = 0.5     # contact region vs level-0 prism / water: larger overlap rejects the group
    pier_gap_m: float = 0.051
    conform_tol_m: float = 1e-6
    joint_m: float = 0.0025           # half-width of the declared joint gap on diverging edges
    declare_crossings: bool = False
    reject_free_ends: bool = True     # an approach truncated at a foreign ELEVATED surface leaves an unowned end
    # BRG-3 (compiler/real/DESIGN_BRG3.md): per-cell ownership. A level <= 0 prism counts only where it OCCUPIES the
    # refline height band (occupies(); a tunnel 5 m below an approach is a stack, not a conflict); approach cells it
    # occupies are carved (owned by the prism, declared); only centreline occupation ends an approach. False = REF-2
    # whole-group rule (2D prism test, any prism truncation is a rejected free end), kept for fail-first tests.
    cell_ownership: bool = True
    # BRG-3: a replaced elevated feature's footprint must be re-owned by the refline strip (DESIGN_REF2 invariant 4 as
    # a rule, not only a report): uncovered share above this rejects the group (DECK_FOOTPRINT_NOT_OWNED)
    deck_cover_tol: float = 0.02
    # BRG-3b: coverage is measured against the EMITTED deck tops (not the strip F with its approaches), per replaced
    # member and per group; an uncovered pocket (after opening by deck_cover_open_m, which drops mesh slivers) larger
    # than deck_cover_hole_m2 is lost deck too (a gap between deck sections stays below 2 % of a long group)
    deck_cover_hole_m2: float = 0.5
    deck_cover_open_m: float = 0.05
    # BRG-4 S1 (compiler/real/DESIGN_BRG4.md INV-6): conformance is ownership-aware for EVERY group. A level-0 vertex
    # that is conformed onto the bridge edge must not be pushed onto or through another surface (declared
    # CONFORM_INTO_FOREIGN / CONFORM_COLLAPSES_STACK, rejected before the exact gate). False = previous behaviour
    # (fail-first comparator). coincide_m is the exact gate's coincidence distance T (Policy), not a new constant.
    conform_ownership: bool = True
    coincide_m: float = Policy().coincide_mm / 1000.0
    # BRG-4 S1 (INV-7): an INFERRED pier loses its premise where its exact top polygon overlaps the contact region C
    # (withdrawn, declared pier_under_contact); its bearing is the minimum underside over the exact footprint.
    # False = previous behaviour (5 sample points, no contact test).
    pier_support_rule: bool = True
    # BRG-4 S2: a CENTRELINE carve cell is decided on the exact occupancy predicate (see cell_occupied_exact); False =
    # the conservative screening alone (previous behaviour, fail-first comparator)
    exact_centre_carve: bool = True


def occupies(z_prism, z_ref, P: Params):
    """THE prism predicate (BRG-3): a foreign level <= 0 prism surface at height z_prism occupies the refline surface
    at height z_ref iff it reaches the band above z_ref - gap (the slab/approach clearance)."""
    return np.asarray(z_prism, float) >= np.asarray(z_ref, float) - P.gap_m


def prism_index(others, box):
    """Every non-vertical triangle (both facings) of the level <= 0 prisms (buildings, piers, tunnels, structures)."""
    return SurfaceIndex([(f.verts, f.tris) for f in others if level_of(f) <= 0 and f.cls in NON_CUTTABLE], box,
                        facing=0)


# ---------------------------------------------------------------------------------------------------------------------
# 1. mesh one group on its shared node grid
# ---------------------------------------------------------------------------------------------------------------------
def truncate_approaches(site: Site, others, elev: SurfaceIndex, box, P: Params) -> dict:
    """Shorten each approach (moving outward from the deck) to the last station before its cross-section meets a
    surface this group cannot own: a non-group elevated surface within deck_sep_m of the refline height, or a level-0
    prism (building, tunnel, pier). The end row there is a declared free joint (no road link model)."""
    road = site.road                    # integrate() passes a PRIVATE copy: truncation never reaches the caller's Road
    if P.cell_ownership:
        prism = prism_index(others, box)
    else:
        prism = SurfaceIndex([(f.verts, f.tris) for f in others if level_of(f) == 0 and f.cls in NON_CUTTABLE], box)
    secs = list(road.sections)
    dk = [i for i, x in enumerate(secs) if x[2] == "deck"]
    if not dk:
        return {}
    s_dk0, s_dk1 = secs[dk[0]][0], secs[dk[-1]][1]
    out = {}

    def blocked(s):
        t = np.linspace(-float(road.wr([s])[0]), float(road.wl([s])[0]), 7)
        S = np.full(len(t), s)
        xy = road.ref.point(S, t)
        z = road.z(S, t)
        pi, ez = elev.heights(xy)
        why = []
        if len(pi) and (np.abs(ez - z[pi]) < P.deck_sep_m).any():
            why.append("non_group_elevated")
        pi, pz = prism.heights(xy)
        if P.cell_ownership:
            # only an OCCUPYING prism on the central third of the cross-section ends the approach; off-centre
            # occupation is carved per cell (mesh_group)
            k = occupies(pz, z[pi], P) & (pi >= 2) & (pi <= 4)
            if k.any():
                why.append("level0_prism")
        elif len(pi):
            why.append("level0_prism")
        return why
    for side, rng in (("start", np.arange(s_dk0, secs[0][0] - 1e-9, -0.5)), ("end", np.arange(s_dk1, secs[-1][1] + 1e-9, 0.5))):
        cut = None
        for s in rng[1:]:
            why = blocked(float(s))
            if why:
                cut = (float(s) + (0.5 if side == "start" else -0.5), why)
                break
        if cut is None:
            continue
        sc, whys = cut
        why = "non_group_elevated" if "non_group_elevated" in whys else whys[0]      # the rejecting reason wins a tie
        if side == "start":
            secs = [(max(a, sc), b, k, l, n) for a, b, k, l, n in secs if b > sc + 0.5]
        else:
            secs = [(a, min(b, sc), k, l, n) for a, b, k, l, n in secs if a < sc - 0.5]
        out[side] = {"s_mm": mm(sc), "reason": why}
        if len(whys) > 1:
            out[side]["reasons"] = sorted(whys)             # a same-station tie is declared, not hidden
    road.sections = secs
    return out


def occupied_cells(G, rc, prism: SurfaceIndex, P: Params):
    """THE cell-occupancy test (screening: highest vertex of the prism triangle against the cell's lowest node, positive
    plan overlap). rc: (k, 2) cell indices. -> (index into rc, prism triangle index) pairs. Used for the carve and,
    after replanning, to prove that every carved cell still has a surviving owner."""
    quads = np.stack([G[:-1, :-1, :2], G[:-1, 1:, :2], G[1:, 1:, :2], G[1:, :-1, :2]], axis=2)
    zmin = np.minimum(np.minimum(G[:-1, :-1, 2], G[:-1, 1:, 2]), np.minimum(G[1:, 1:, 2], G[1:, :-1, 2]))
    none = (np.zeros(0, np.int64), np.zeros(0, np.int64))
    if prism is None or not len(prism.P) or not len(rc):
        return none
    cp = shapely.polygons(quads[rc[:, 0], rc[:, 1]])
    ci, ti = prism.tree.query(cp, predicate="intersects")
    if not len(ci):
        return none
    occ = occupies(prism.P[ti, :, 2].max(1), zmin[rc[ci, 0], rc[ci, 1]], P)
    ci, ti = ci[occ], ti[occ]
    if not len(ci):
        return none
    pos = shapely.area(shapely.intersection(cp[ci], shapely.polygons(prism.P[ti, :, :2]))) > 1e-9
    return ci[pos], ti[pos]


def carved_cells_without_owner(M, kept, box, P: Params) -> int:
    """After replanning: number of carved cells that no SURVIVING prism (kept features, as emitted) occupies."""
    rc = np.argwhere(M["carved"])
    if not len(rc):
        return 0
    surv = SurfaceIndex([(f.verts, f.tris) for f in kept if not f.lines and len(f.tris) and level_of(f) <= 0
                         and f.cls in NON_CUTTABLE], box, facing=0)
    ci, _ = occupied_cells(M["G"], rc, surv, P)
    return int(len(rc) - len(np.unique(ci)))


def cell_occupied_exact(G, r, c, tris, P: Params) -> bool:
    """Exact version of occupies() on one grid cell (BRG-4 S2): the cell is the two triangles of Road.strip; on every
    positive-area overlap piece with a prism triangle (prism height - refline height + gap) is linear, so its maximum is
    at a vertex of the piece: occupied iff that maximum >= 0 (prism >= refline - gap) on some piece."""
    a, b, d, e = G[r, c], G[r + 1, c], G[r + 1, c + 1], G[r, c + 1]
    for cell in (np.array([a, b, d]), np.array([a, d, e])):
        cp = shapely.polygons(cell[:, :2])
        if shapely.area(cp) <= 1e-12:
            continue
        for tri in tris:
            ov = shapely.intersection(cp, shapely.polygons(tri[:, :2]))
            if ov.is_empty or ov.area <= 1e-9:
                continue
            q = shapely.get_coordinates(ov)
            if (_plane_z(tri, q) - _plane_z(cell, q) + P.gap_m).max() >= 0.0:
                return True
    return False


def carve_cells(G, slab_cell, deck_row, fr, prism: SurfaceIndex, P: Params):
    """BRG-3 per-cell ownership of the approach (contact, non-deck) cells. A cell is CARVED (owned by the prism, not by
    the refline) iff a prism triangle overlaps it with positive area and occupies() its height band (conservative:
    the triangle's highest vertex against the cell's lowest node). -> (carved (n-1, m-1) bool, offenders, problems)
    problems: carve needed in a deck-adjacent row or on a centreline cell (the owned approach must stay one
    connected strip from the deck to its end row): declared conflicts, never silently carved."""
    n, m = G.shape[:2]
    carved = np.zeros((n - 1, m - 1), bool)
    if prism is None or not len(prism.P):
        return carved, [], []
    # approach cells only: a cell touching a deck row is never carved (deck contact cells stay under the
    # CONTACT_OVER_LEVEL0_PRISM rule of conflicts(); the abutment / joint logic owns the deck ends)
    cell_deck = deck_row[:-1] | deck_row[1:]
    rc = np.argwhere((~slab_cell & ~cell_deck)[:, None] & np.ones((1, m - 1), bool))
    if not len(rc):
        return carved, [], []
    ci, ti = occupied_cells(G, rc, prism, P)
    if not len(ci):
        return carved, [], []
    jc = {j for j in range(m - 1) if fr[j] <= 0.0 <= fr[j + 1]}          # centreline column(s)
    problems = []
    for k in np.unique(ci):
        rr, cc = int(rc[k, 0]), int(rc[k, 1])
        if cc in jc:
            # BRG-4 S2: the screening above is conservative (highest prism vertex vs lowest cell node). A CENTRELINE
            # cell ends the owned approach, so it is decided on the exact predicate: only a prism that occupies the
            # refline band at some point of the positive-area overlap makes the problem (never carves more than before)
            if P.exact_centre_carve and not cell_occupied_exact(G, rr, cc, prism.P[ti[ci == k]], P):
                continue
            problems.append({"code": "CARVE_ON_CENTRELINE", "row": rr, "col": cc})
        else:
            carved[rr, cc] = True
    return carved, sorted(set(ti.tolist())), problems


def carve_owners(others, M, box, P: Params) -> list:
    """The prism features that own carved cells (declared in the group report; sorted, complete)."""
    G, carved = M["G"], M["carved"]
    quads = np.stack([G[:-1, :-1], G[:-1, 1:], G[1:, 1:], G[1:, :-1]], axis=2)[carved]      # (k, 4, 3)
    cps = shapely.polygons(quads[:, :, :2])
    zmin = quads[:, :, 2].min(1)
    cb = shapely.bounds(shapely.union_all(cps))
    out = set()
    for f in others:
        if level_of(f) > 0 or f.cls not in NON_CUTTABLE or not len(f.tris):
            continue
        v = f.verts
        if v[:, 0].max() < cb[0] or v[:, 0].min() > cb[2] or v[:, 1].max() < cb[1] or v[:, 1].min() > cb[3]:
            continue
        Pt = v[np.asarray(f.tris, np.int64)]
        Pt = Pt[np.abs(_tri_normals_z(Pt)) > 1e-9]
        if not len(Pt):
            continue
        tp = shapely.polygons(Pt[:, :, :2])
        ti, ci = shapely.STRtree(cps).query(tp, predicate="intersects")
        if not len(ti):
            continue
        ok = occupies(Pt[ti, :, 2].max(1), zmin[ci], P) & \
            (shapely.area(shapely.intersection(tp[ti], cps[ci])) > 1e-9)
        if ok.any():
            out.add(f"{f.source_id}:{f.key}")
    return sorted(out)                                    # complete: a declared owner list is never capped


def mesh_group(site: Site, ground: SurfaceIndex, elev: SurfaceIndex, P: Params, prism: SurfaceIndex = None) -> dict:
    road = site.road
    must = sorted({x for s in road.sections for x in s[:2]})
    st = road.stations(road.sections[0][0], road.sections[-1][1], must=must, ds_max=P.ds_max)
    fr = road.lateral_fracs(max_dt=P.max_dt)
    G, Tt = road.grid(st, fr)
    n = len(st)
    sec_rows = []
    for (sa, sb, kind, level, name) in road.sections:
        i0, i1 = int(np.argmin(np.abs(st - sa))), int(np.argmin(np.abs(st - sb)))
        if i1 > i0:
            sec_rows.append((i0, i1, kind, level, name))
    th = np.zeros(n)
    deck_row = np.zeros(n, bool)
    for i0, i1, kind, level, name in sec_rows:
        if kind != "deck":
            continue
        deck_row[i0:i1 + 1] = True
        # clearance over each slab cell (rows + mid-rows, 4x lateral density); each row takes the min of its 2 cells
        sq = np.unique(np.r_[st[i0:i1 + 1], 0.5 * (st[i0:i1] + st[i0 + 1:i1 + 1])])
        fq = np.interp(np.linspace(0, len(fr) - 1, 4 * (len(fr) - 1) + 1), np.arange(len(fr)), fr)
        Gq, _ = road.grid(sq, fq)
        Q = Gq.reshape(-1, 3)
        g0 = ground.top(Q[:, :2])
        g1 = elev.top(Q[:, :2], zcap=Q[:, 2] - P.gap_m)
        gz = np.fmax(g0, g1).reshape(len(sq), -1)
        cq = np.nanmin(np.where(np.isfinite(gz), Gq[..., 2] - gz, np.inf), axis=1)
        ri = np.searchsorted(sq, st[i0:i1 + 1])
        cell = np.array([cq[ri[k]:ri[k + 1] + 1].min() for k in range(len(ri) - 1)])
        # every vertex of the surfaces below that lies inside a cell bounds that cell too (the minimum of the
        # piecewise-linear separation is at a vertex of either mesh or at an edge crossing, sampled densely above)
        for idx, zcap in ((ground, None), (elev, True)):
            if not len(idx.P):
                continue
            Vg = np.unique(idx.P.reshape(-1, 3), axis=0)
            box = (G[i0:i1 + 1, :, 0].min(), G[i0:i1 + 1, :, 1].min(), G[i0:i1 + 1, :, 0].max(), G[i0:i1 + 1, :, 1].max())
            Vg = Vg[(Vg[:, 0] >= box[0]) & (Vg[:, 0] <= box[2]) & (Vg[:, 1] >= box[1]) & (Vg[:, 1] <= box[3])]
            if not len(Vg):
                continue
            sv, tv = road.ref.st(Vg[:, :2])
            inside = (sv > st[i0]) & (sv < st[i1]) & (tv <= road.wl(sv) + 0.05) & (tv >= -road.wr(sv) - 0.05)
            sv, tv, zv = sv[inside], tv[inside], Vg[inside, 2]
            cv = road.z(sv, tv) - zv
            if zcap:
                keep = cv >= P.gap_m                              # only elevated surfaces below the deck count
                sv, cv = sv[keep], cv[keep]
            ci = np.clip(np.searchsorted(st[i0:i1 + 1], sv) - 1, 0, len(cell) - 1)
            np.minimum.at(cell, ci, cv)
        clr = np.minimum(np.r_[cell, np.inf], np.r_[np.inf, cell])
        th[i0:i1 + 1] = np.clip(clr - P.gap_m, 0.0, P.slab_max_m)
    th = np.floor(th * 1000.0) / 1000.0                       # mm: the slab is never thicker than the clearance allows
    slab_ok = deck_row & (th >= P.slab_min_m)
    slab_runs = [(a, b) for a, b in runs(slab_ok) if b - a >= 1]
    slab_cell = np.zeros(n - 1, bool)
    for a, b in slab_runs:
        slab_cell[a:b] = True
    # the strip must not fold in plan (an inner-curve offset beyond the radius): reject the group if it does
    t1 = np.stack([G[:-1, :-1, :2], G[1:, :-1, :2], G[1:, 1:, :2]], axis=2).reshape(-1, 3, 2)
    t2 = np.stack([G[:-1, :-1, :2], G[1:, 1:, :2], G[:-1, 1:, :2]], axis=2).reshape(-1, 3, 2)
    a1 = (t1[:, 1, 0] - t1[:, 0, 0]) * (t1[:, 2, 1] - t1[:, 0, 1]) - (t1[:, 1, 1] - t1[:, 0, 1]) * (t1[:, 2, 0] - t1[:, 0, 0])
    a2 = (t2[:, 1, 0] - t2[:, 0, 0]) * (t2[:, 2, 1] - t2[:, 0, 1]) - (t2[:, 1, 1] - t2[:, 0, 1]) * (t2[:, 2, 0] - t2[:, 0, 0])
    sg = np.sign(np.median(np.r_[a1, a2]))
    folds = int(((a1 * sg) <= 0).sum() + ((a2 * sg) <= 0).sum())
    if folds:
        return {"folds": folds}
    # BRG-3: approach cells occupied by a foreign prism are carved (owned by the prism)
    carved, carve_tris, carve_problems = carve_cells(G, slab_cell, deck_row, fr, prism, P) if P.cell_ownership \
        else (np.zeros((n - 1, len(fr) - 1), bool), [], [])
    # contact region C: every OWNED top cell without a slab under it
    quads = np.stack([G[:-1, :-1, :2], G[:-1, 1:, :2], G[1:, 1:, :2], G[1:, :-1, :2]], axis=2)   # (n-1, m-1, 4, 2)
    cq = quads[~slab_cell[:, None] & ~carved].reshape(-1, 4, 2)
    C = shapely.union_all(shapely.polygons(cq)) if len(cq) else shapely.Polygon()
    F = shapely.union_all(shapely.polygons(quads[~carved].reshape(-1, 4, 2)))
    # internal transition rows (contact <-> slab): abutment walls from the deck top down to the kept ground
    trans = []
    for a, b in slab_runs:
        if a > 0:
            trans.append(a)
        if b < n - 1:
            trans.append(b)
    # conform segments: outer edges of contact cells + the two end rows when their cell is contact
    segs = []
    for k in np.flatnonzero(~slab_cell):
        if not carved[k, 0]:
            segs.append(G[k:k + 2, 0])
        if not carved[k, -1]:
            segs.append(G[k:k + 2, -1])
    if not slab_cell[0]:
        segs += [G[0, j:j + 2] for j in range(G.shape[1] - 1) if not carved[0, j]]
    if not slab_cell[-1]:
        segs += [G[-1, j:j + 2] for j in range(G.shape[1] - 1) if not carved[-1, j]]
    # BRG-3: every edge between an owned contact cell and a carved cell is outer edge too (road-first conformance of
    # the level-0 surfaces left in the carved cell); row-major, deterministic
    carve_edges = 0
    if carved.any():
        own = ~carved & ~slab_cell[:, None]
        for r, c in np.argwhere(own):
            if c > 0 and carved[r, c - 1]:
                segs.append(G[r:r + 2, c])
                carve_edges += 1
            if c < carved.shape[1] - 1 and carved[r, c + 1]:
                segs.append(G[r:r + 2, c + 1])
                carve_edges += 1
            if r > 0 and carved[r - 1, c]:
                segs.append(G[r, c:c + 2])
                carve_edges += 1
            if r < carved.shape[0] - 1 and carved[r + 1, c]:
                segs.append(G[r + 1, c:c + 2])
                carve_edges += 1
    # diverging edges: the outer edge of a contact cell next to a transition row ends at a node whose ground is NOT
    # conformed (it stays below the deck). Ground and top would share that plan edge with different heights at one
    # end, which the gate's exact projection (up axis within 2^-12 rad of ENU up) turns into a sliver overlap. Such
    # an edge gets a declared joint gap instead (as the M2-b 5 mm joint): the ground is cut joint_m beyond it.
    tset = set(trans)
    div = []
    for k in np.flatnonzero(~slab_cell):
        if k in tset or (k + 1) in tset:
            div += [G[k:k + 2, 0], G[k:k + 2, -1]]
    if div:
        divset = {tuple(np.round(d[:, :2].ravel(), 9)) for d in div}
        segs = [g for g in segs if tuple(np.round(g[:, :2].ravel(), 9)) not in divset]
        joint = shapely.union_all(shapely.buffer(shapely.linestrings(np.array(div)[:, :, :2]), P.joint_m,
                                                 cap_style="flat"))
        Cg = shapely.union_all([C, joint])
    else:
        Cg = C
    return {"st": st, "fr": fr, "G": G, "T": Tt, "th": th, "sec_rows": sec_rows, "slab_runs": slab_runs, "Ccut": Cg,
            "joint_segments": len(div),
            "slab_cell": slab_cell, "C": C, "F": F, "conform_segs": np.array(segs) if segs else np.zeros((0, 2, 3)),
            "transition_rows": sorted(set(trans)), "carved": carved, "carve_tris": carve_tris,
            "carve_problems": carve_problems, "carve_edges": carve_edges}


class Conformer:
    """z on the refline outer edge (piecewise linear along the emitted edge segments) for points ON it. Exact refline
    nodes return their own z; nodes in `exclude` (contact/slab transition corners) are not conformed."""

    def __init__(self, segs, tol, exclude=()):
        self.segs = segs
        self.tol = tol
        self.tree = shapely.STRtree(shapely.linestrings(segs[:, :, :2])) if len(segs) else None
        self.node = {}
        for A, B in segs:
            self.node[(float(A[0]), float(A[1]))] = float(A[2])
            self.node[(float(B[0]), float(B[1]))] = float(B[2])
        self.exclude = {(float(x), float(y)) for x, y in exclude}

    def z(self, xy):
        xy = np.atleast_2d(np.asarray(xy, float))
        out = np.full(len(xy), np.nan)
        if self.tree is None:
            return out
        pi, si = self.tree.query(shapely.points(xy), predicate="dwithin", distance=self.tol)
        if len(pi):
            A, B = self.segs[si, 0], self.segs[si, 1]
            d = B[:, :2] - A[:, :2]
            L2 = np.maximum((d * d).sum(1), 1e-30)
            u = np.clip(((xy[pi] - A[:, :2]) * d).sum(1) / L2, 0.0, 1.0)
            z = A[:, 2] + u * (B[:, 2] - A[:, 2])
            order = np.lexsort((si, pi))                            # deterministic: lowest segment index wins
            pi, z = pi[order], z[order]
            first = np.r_[True, pi[1:] != pi[:-1]]
            out[pi[first]] = z[first]
        for k, (x, y) in enumerate(xy):
            key = (float(x), float(y))
            if key in self.exclude:
                out[k] = np.nan
            elif key in self.node:
                out[k] = self.node[key]
        return out


# ---------------------------------------------------------------------------------------------------------------------
# 2. cut level-0 surfaces by C: pass 1 differences + corner points, pass 2 triangulation on canonical corners
# ---------------------------------------------------------------------------------------------------------------------
def cut_pass1(V, T, C, box):
    """-> None or (hit mask, D = union(hit triangles) - C, removed m2)."""
    T = np.asarray(T, np.int64)
    if not len(T):
        return None
    P = V[T]
    x0, y0, x1, y1 = box
    near = (P[:, :, 0].max(1) >= x0) & (P[:, :, 0].min(1) <= x1) & (P[:, :, 1].max(1) >= y0) & (P[:, :, 1].min(1) <= y1)
    if not near.any():
        return None
    hit = np.zeros(len(T), bool)
    hit[near] = shapely.intersects(shapely.polygons(P[near][:, :, :2]), C)
    if not hit.any():
        return None
    U = shapely.union_all(shapely.polygons(P[hit][:, :, :2]))
    D = shapely.difference(U, C)
    return hit, D, float(shapely.area(U) - shapely.area(D))


def corner_points(D, Cb, nodes, tol):
    """Vertices of D on C's boundary that are not refline nodes (feature borders crossing the refline edge)."""
    c = shapely.get_coordinates(D)
    if not len(c):
        return np.zeros((0, 2))
    on = shapely.dwithin(shapely.points(c), Cb, tol)
    out = [q for q in c[on] if (float(q[0]), float(q[1])) not in nodes]
    return np.array(out) if out else np.zeros((0, 2))


class Canon:
    """Canonical coordinates of corner points shared by several features (first in sorted order wins)."""

    def __init__(self, pts, tol, nodes=()):
        self.tol = tol
        self.z = {}                                        # canonical point -> height (first feature computing it)
        nodes = np.unique(np.asarray(list(nodes), float).reshape(-1, 2), axis=0) if len(nodes) else np.zeros((0, 2))
        pts = np.unique(np.asarray(pts, float).reshape(-1, 2), axis=0) if len(pts) else np.zeros((0, 2))
        keep = list(nodes)                                 # refline nodes are canonical; corners near them merge in
        ntree = shapely.STRtree(shapely.points(nodes)) if len(nodes) else None
        extra = []
        for q in pts:                                      # sorted (np.unique): deterministic clustering
            if ntree is not None and len(ntree.query(shapely.points(q), predicate="dwithin", distance=tol)):
                continue
            if not extra or np.min(np.hypot(*(np.array(extra) - q).T)) > tol:
                extra.append(q)
        keep += extra
        self.pts = np.array(keep) if keep else np.zeros((0, 2))
        self.tree = shapely.STRtree(shapely.points(self.pts)) if len(self.pts) else None

    def snap(self, xy):
        xy = np.array(xy, float)
        if self.tree is None or not len(xy):
            return xy
        pi, ci = self.tree.query(shapely.points(xy), predicate="dwithin", distance=self.tol)
        order = np.lexsort((ci, pi))
        pi, ci = pi[order], ci[order]
        first = np.r_[True, pi[1:] != pi[:-1]] if len(pi) else np.zeros(0, bool)
        xy[pi[first]] = self.pts[ci[first]]
        return xy


def cut_pass2(V, T, hit, D, conform: Conformer, canon: Canon):
    """-> (V2, T2, conform_edit_max_m, n_conformed, conformed points (k,3))."""
    T = np.asarray(T, np.int64)
    bx = shapely.bounds(D) if not D.is_empty else (0, 0, 0, 0)
    sub = SurfaceIndex([(V, T[hit])], (bx[0] - 1, bx[1] - 1, bx[2] + 1, bx[3] + 1), facing=0)
    up = _tri_normals_z(V[T[hit]]).mean() >= 0
    new_tri = []
    for part in shapely.get_parts(D):
        if part.geom_type != "Polygon" or part.area <= 0:
            continue
        tri = shapely.get_parts(shapely.constrained_delaunay_triangles(part))
        if len(tri):
            new_tri.append(np.stack([shapely.get_coordinates(t)[:3] for t in tri]))
    keepT = T[~hit]
    used = np.unique(keepT) if len(keepT) else np.zeros(0, np.int64)
    Vk = V[used]
    remap = np.full(len(V), -1, np.int64)
    remap[used] = np.arange(len(used))
    T2 = remap[keepT] if len(keepT) else np.zeros((0, 3), np.int64)
    edit_max, n_conf, cpts = 0.0, 0, np.zeros((0, 3))
    if new_tri:
        X = np.concatenate(new_tri)
        flat = X.reshape(-1, 2)
        uniq, inv = np.unique(flat, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        lut = {(float(a), float(b)): float(c) for a, b, c in V[np.unique(T[hit])]}
        z0 = np.array([lut.get((float(a), float(b)), np.nan) for a, b in uniq])
        orig = np.isfinite(z0)
        miss = ~orig
        if miss.any():
            zt = sub.top(uniq[miss])
            bad = np.isnan(zt)
            if bad.any():
                zt[bad] = sub.nearest_z(uniq[miss][bad])
            z0[miss] = zt
        uc = canon.snap(uniq)
        zc = conform.z(uc)
        on = np.isfinite(zc)
        z = np.where(on, zc, z0)
        for k in np.flatnonzero(~orig & ~on):              # shared new vertices: ONE height for every feature
            key = (float(uc[k, 0]), float(uc[k, 1]))
            if key in canon.z:
                z[k] = canon.z[key]
            else:
                canon.z[key] = float(z[k])
        if on.any():
            edit_max = float(np.abs(zc[on] - z0[on]).max())
            n_conf = int(on.sum())
            cpts = np.c_[uc[on], zc[on]]
        Vn = np.c_[uc, z]
        Tn = inv.reshape(-1, 3)
        nz = _tri_normals_z(Vn[Tn])
        flip = (nz < 0) if up else (nz > 0)
        Tn = np.where(flip[:, None], Tn[:, [0, 2, 1]], Tn)[np.abs(nz) > 0] + len(Vk)
        Vk = np.r_[Vk, Vn]
        T2 = np.r_[T2, Tn]
    return Vk, T2, edit_max, n_conf, cpts


def insert_on_boundary(V, T, pts, tol):
    """Split every boundary triangle whose boundary edge carries one of `pts` (k, 3) (exact T-junction removal: the
    refline mesh gets the level-0 corner vertices, so both sides share the identical vertex)."""
    if not len(pts) or not len(T):
        return V, T
    T = np.asarray(T, np.int64)
    E = np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]
    key = np.sort(E, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    bnd = np.flatnonzero(cnt[inv.reshape(-1)] == 1)
    segs = shapely.linestrings(V[E[bnd]][:, :, :2])
    tree = shapely.STRtree(segs)
    pi, si = tree.query(shapely.points(pts[:, :2]), predicate="dwithin", distance=tol)
    if not len(pi):
        return V, T
    add = {}
    nv = len(V)
    newV = []
    for p_, s_ in sorted(zip(pi.tolist(), si.tolist())):
        e = bnd[s_]
        a, b = V[E[e, 0], :2], V[E[e, 1], :2]
        q = pts[p_, :2]
        if np.hypot(*(q - a)) < tol or np.hypot(*(q - b)) < tol:
            continue
        u = float(np.dot(q - a, b - a) / max(np.dot(b - a, b - a), 1e-30))
        add.setdefault(e % len(T), []).append((u, e // len(T), nv + len(newV)))
        newV.append(pts[p_])
    if not add:
        return V, T
    V = np.r_[V, np.array(newV)]
    out = [T[i] for i in range(len(T)) if i not in add]
    for i in sorted(add):
        tris = [tuple(T[i])]
        for k in sorted({kk for _, kk, _ in add[i]}):   # edge k of the ORIGINAL triangle: (t[k], t[k+1])
            a0, b0 = T[i][k], T[i][(k + 1) % 3]
            ins = [vid for u_, kk, vid in sorted(add[i]) if kk == k]
            nxt = []
            for t in tris:
                pos = [j for j in range(3) if t[j] == a0 and t[(j + 1) % 3] == b0]
                if not pos:
                    nxt.append(t)
                    continue
                j = pos[0]
                c = t[(j + 2) % 3]
                chain = [a0] + ins + [b0]
                nxt += [(chain[q], chain[q + 1], c) for q in range(len(chain) - 1)]
            tris = nxt
        out += [np.array(t) for t in tris]
    return V, np.array(out, np.int64)


# ---------------------------------------------------------------------------------------------------------------------
# 3. conflict register (before any edit)
# ---------------------------------------------------------------------------------------------------------------------
def conflicts(site: Site, M: dict, feats, top_idx: SurfaceIndex, P: Params) -> list:
    out = []
    F, C = M["F"], M["C"]
    shapely.prepare(F)
    shapely.prepare(C)
    fb = shapely.bounds(F)
    for f in feats:
        if f.lines or not len(f.tris) or (f.source_id, f.key) in site.replace or (f.source_id, f.key) in site.piers:
            continue
        Pt = f.verts[np.asarray(f.tris, np.int64)]
        if Pt[:, :, 0].max() < fb[0] or Pt[:, :, 0].min() > fb[2] or Pt[:, :, 1].max() < fb[1] or \
                Pt[:, :, 1].min() > fb[3]:
            continue
        lv = level_of(f)
        nz = _tri_normals_z(Pt)
        flat = np.abs(nz) > 1e-9
        polys = shapely.polygons(Pt[:, :, :2])
        if lv >= 1:
            k = flat & shapely.intersects(polys, F)
            if not k.any():
                continue
            ov = shapely.intersection(polys[k], F)
            ok = shapely.area(ov) > 1e-4
            if not ok.any():
                continue
            # vertical separation at the overlap points (representative points + vertices of the overlaps)
            pts = np.r_[shapely.get_coordinates(shapely.point_on_surface(ov[ok])),
                        shapely.get_coordinates(ov[ok])]
            fz = SurfaceIndex([(f.verts, f.tris)], fb, facing=0).heights(pts)
            tz = top_idx.top(pts)
            sep = np.abs(tz[fz[0]] - fz[1])
            sep = sep[np.isfinite(sep)]
            if len(sep) and sep.min() < P.deck_sep_m:
                out.append({"code": "DECK_DECK_OVERLAP", "with": f"{f.source_id}:{f.key}", "class": f.cls,
                            "overlap_mm2": int(round(float(shapely.area(ov[ok]).sum()) * 1e6)),
                            "min_separation_mm": mm(sep.min())})
        elif f.cls in NON_CUTTABLE and not is_banded(f):
            k = flat & shapely.intersects(polys, C)
            if not k.any():
                continue
            if P.cell_ownership:
                # BRG-3: only prism triangles that occupy() the refline band count (any facing: a tunnel bore's
                # crown is down-facing seen from the road above it)
                ki = np.flatnonzero(k)
                ov = shapely.intersection(polys[ki], C)
                hit = shapely.area(ov) > 0
                ki, ov = ki[hit], ov[hit]
                if not len(ki):
                    continue
                zr = np.array([np.nanmin(np.r_[top_idx.top(shapely.get_coordinates(o)), np.inf]) for o in ov])
                occ = occupies(Pt[ki, :, 2].max(1), zr, P) | ~np.isfinite(zr)
                a = float(shapely.union_all(ov[occ]).area) if occ.any() else 0.0
                if a > P.prism_overlap_m2:
                    out.append({"code": "CONTACT_OVER_LEVEL0_PRISM", "with": f"{f.source_id}:{f.key}", "class": f.cls,
                                "overlap_mm2": int(round(a * 1e6))})
                continue
            a = float(shapely.area(shapely.intersection(polys[k & (nz > 0)], C)).sum()) if (k & (nz > 0)).any() else 0.0
            if a > P.prism_overlap_m2:
                out.append({"code": "CONTACT_OVER_LEVEL0_PRISM", "with": f"{f.source_id}:{f.key}", "class": f.cls,
                            "overlap_mm2": int(round(a * 1e6))})
    return out


class TriSet:
    """Non-vertical triangles of tagged features inside a plan box (INV-6: who stands where). items: [(tag, V, T)]."""

    def __init__(self, items, box):
        x0, y0, x1, y1 = box
        Ps, tags = [], []
        for tag, V, T in items:
            if not len(T):
                continue
            P = V[np.asarray(T, np.int64)]
            k = (P[:, :, 0].max(1) >= x0) & (P[:, :, 0].min(1) <= x1) & (P[:, :, 1].max(1) >= y0) & \
                (P[:, :, 1].min(1) <= y1) & (np.abs(_tri_normals_z(P)) > 1e-9)
            if k.any():
                Ps.append(P[k])
                tags += [tag] * int(k.sum())
        self.P = np.concatenate(Ps) if Ps else np.zeros((0, 3, 3))
        self.tag = tags
        self.poly = shapely.polygons(self.P[:, :, :2]) if len(self.P) else np.zeros(0, object)
        self.tree = shapely.STRtree(self.poly) if len(self.P) else None


def _stack_state(own, F: TriSet, own_tag, T: float) -> dict:
    """{foreign tag: True if the surface of `own` (one triangle (3,3)) is within T of that foreign surface, or crosses it,
    somewhere over their positive-area plan overlap}. The separation is linear on each convex overlap piece, so its
    extremes are at the piece's vertices."""
    out = {}
    if F.tree is None:
        return out
    poly = shapely.polygons(own[:, :2])
    for t in np.sort(F.tree.query(poly, predicate="intersects")):
        tag = F.tag[t]
        if tag == own_tag:
            continue
        ov = shapely.intersection(poly, F.poly[t])
        if shapely.area(ov) <= 1e-9:                      # touching along a border / at a corner: adjacent, not competing
            continue
        q = shapely.get_coordinates(ov)
        d = _plane_z(own, q) - _plane_z(F.P[t], q)
        bad = bool(np.abs(d).min() <= T or (d.min() < 0.0 < d.max()))
        out[tag] = out.get(tag, False) or bad
    return out


def conform_conflicts(results, F_before: TriSet, F_after: TriSet, P: Params) -> list:
    """BRG-4 INV-6. results: [(tag, V2, T2, conformed points (k, 3) [x, y, z_new], z_old (k,))] of every cut level-0
    feature. A conformed vertex is an edit; the edit is a conflict when, over the plan area of its incident triangles,
    the feature's surface is within T of (or crosses) ANOTHER surface that it was not within T of (and did not cross)
    before the edit. Coincidence that existed before the edit is not caused by the conformance (it stays the exact
    gate's business). Foreign surfaces: every other feature of the scene as emitted (cut features after their own cut),
    never the group's own new features. -> sorted register entries."""
    T = P.coincide_m
    pend = {r[0] for r in results}
    agg = {}
    for tag, V, Tr, cp, z_old in results:
        if not len(cp):
            continue
        Tr = np.asarray(Tr, np.int64)
        idx = {}
        for k, (x, y, z) in enumerate(cp):
            if abs(float(z) - float(z_old[k])) > 1e-9 and np.isfinite(z_old[k]):
                idx[(float(x), float(y))] = float(z_old[k])
        if not idx:
            continue
        vkey = [(float(a), float(b)) for a, b in V[:, :2]]
        conf_v = np.array([k in idx for k in vkey])
        tris = np.flatnonzero(conf_v[Tr].any(1))
        entries = {}
        for ti in tris:
            after = V[Tr[ti]].copy()
            before = after.copy()
            for j, vi in enumerate(Tr[ti]):
                if vkey[vi] in idx:
                    before[j, 2] = idx[vkey[vi]]
            sa = _stack_state(after, F_after, tag, T)
            sb = _stack_state(before, F_before, tag, T)
            for w, bad in sa.items():
                if bad and not sb.get(w, False):
                    e = entries.setdefault(w, {"vertices": set(), "edit": 0.0})
                    for j, vi in enumerate(Tr[ti]):
                        if vkey[vi] in idx:
                            e["vertices"].add(vkey[vi])
                            e["edit"] = max(e["edit"], abs(float(V[vi, 2]) - idx[vkey[vi]]))
        for w, e in entries.items():
            agg[(tag, w)] = {"code": "CONFORM_COLLAPSES_STACK" if w in pend else "CONFORM_INTO_FOREIGN", "feature": tag,
                             "with": w, "vertices": len(e["vertices"]), "edit_max_mm": mm(e["edit"])}
    return sorted(agg.values(), key=lambda c: (c["code"], c["feature"], c["with"]))


# ---------------------------------------------------------------------------------------------------------------------
# 4. emit
# ---------------------------------------------------------------------------------------------------------------------
def _feature(SF, site: Site, key, cls, V, T, attrs, steps, kind=Kind.INFERRED):
    prov = site.prov
    for s in steps:
        prov = prov.with_step(s)
    clean = {k: (int(v) if isinstance(v, bool) else v) for k, v in attrs.items()}
    for k, v in clean.items():
        if isinstance(v, float):
            raise TypeError(f"float attribute {k}")
    return SF(prov.source_id, key, cls, kind, np.asarray(V, np.float64), np.asarray(T, np.int64), clean, prov,
              False, None, INFERRED3)


def group_features(SF, site: Site, M: dict, ground: SurfaceIndex):
    road, G, st, th = site.road, M["G"], M["st"], M["th"]
    out = []
    base = dict(site.attrs, refline_site=site.site_id, refline_plan_dev_mm=mm(road.ref.max_dev_m))
    slabs = []
    for a_, b_ in M["slab_runs"]:
        Vs, Ts, vo = [], [], 0
        for V, T in road.slab(G, a_, b_, th[a_:b_ + 1]):
            Vs.append(V)
            Ts.append(T + vo)
            vo += len(V)
        slabs.append((a_, b_, np.concatenate(Vs), np.concatenate(Ts)))
    carved = M.get("carved")
    for i0, i1, kind, level, name in M["sec_rows"]:
        V, T = Road.strip(G, i0, i1)
        rk = "approach" if kind == "road" else kind
        ncarve = 0
        if carved is not None and carved[i0:i1].any():
            # BRG-3: carved cells are owned by the occupying prism; strip triangles are (cells row-major) x 2
            keep = np.tile(~carved[i0:i1].ravel(), 2)
            ncarve = int((~keep).sum() // 2)
            T = T[keep]
            used = np.unique(T)
            remap = np.full(len(V), -1, np.int64)
            remap[used] = np.arange(len(used))
            V, T = V[used], remap[T]
        a = dict(base, bgt_level=int(level), level=int(level), refline_kind=rk, material="asphalt",
                 z_rule="refline_profile", s_range_mm=f"{mm(st[i0])}-{mm(st[i1])}", stations=int(i1 - i0 + 1),
                 lateral_nodes=int(G.shape[1]))
        if ncarve:
            a["refline_carved_cells"] = ncarve
        cls, steps = "road", ("refline-plan@1", "refline-profile@1", "refline-mesh@1")
        if kind == "deck":
            # the deck is ONE structure feature (as the other Bergen/Rotterdam decks): top + slab underside + fascias
            # on the same nodes; the slab is not a separate drivable component
            mine = [x for x in slabs if x[0] >= i0 and x[1] <= i1]
            if mine:
                Vs, Ts, vo = [V], [T], len(V)
                for a_, b_, Vx, Tx in mine:
                    Vs.append(Vx)
                    Ts.append(Tx + vo)
                    vo += len(Vx)
                V, T = np.concatenate(Vs), np.concatenate(Ts)
                tmin = min(th[x[0]:x[1] + 1].min() for x in mine)
                tmax = max(th[x[0]:x[1] + 1].max() for x in mine)
                a.update(slab_runs=len(mine), thickness_min_mm=mm(tmin), thickness_max_mm=mm(tmax),
                         slab_s_ranges_mm=",".join(f"{mm(st[x[0]])}-{mm(st[x[1]])}" for x in mine),
                         surface_model="solid", material="concrete")
                steps = steps + ("refline-slab@1",)
            cls = "bridge_structure"
        out.append(_feature(SF, site, f"{site.site_id}#refline-{rk}-{mm(st[i0])}", cls, V, T, a, steps))
    for r in M["transition_rows"]:
        top = G[r]
        gz = ground.top(top[:, :2])
        bot = top.copy()
        bot[:, 2] = np.where(np.isfinite(gz) & (gz < top[:, 2]), gz, top[:, 2] - th[r])
        if np.all(top[:, 2] - bot[:, 2] < 1e-3):
            continue
        m = len(top)
        V = np.r_[top, bot]
        j = np.arange(m - 1)
        T = np.r_[np.c_[j, j + 1, m + j + 1], np.c_[j, m + j + 1, m + j]]
        a = dict(base, bgt_level=int(site.deck_level), level=int(site.deck_level), refline_kind="abutment",
                 material="concrete", z_rule="refline_top_to_kept_ground", s_mm=mm(st[r]))
        out.append(_feature(SF, site, f"{site.site_id}#refline-abutment-{mm(st[r])}", "bridge_abutment", V, T, a,
                            ("refline-plan@1", "refline-profile@1", "abutment-wall@1")))
    return out


def replan_band(f, ceilings, gap, lattice=0.1):
    """Building part under the refline group: every vertex above (min ceiling over the part - gap), floored to the
    lattice, is lowered to it (walls collapse onto the new top; collapsed triangles are exactly degenerate and dropped
    by the scene encoder). ceilings: [(SurfaceIndex, offset)], the part must stay below index.bottom - offset.
    The part keeps its key/lineage. -> (V2 or None, info)."""
    V = f.verts
    fp = shapely.union_all(shapely.polygons(V[f.tris][:, :, :2]))
    pts = np.r_[V[:, :2], shapely.get_coordinates(shapely.point_on_surface(fp))]
    Q = [pts]
    for idx, off in ceilings:
        if len(idx.P):
            uv = idx.P.reshape(-1, 3)
            Q.append(uv[shapely.contains_xy(fp, uv[:, 0], uv[:, 1])][:, :2])
    Q = np.concatenate(Q)
    zc = np.full(len(Q), np.nan)
    for idx, off in ceilings:
        zc = np.fmin(zc, idx.bottom(Q) - off)
    if np.isnan(zc).all():
        return V, 0.0                                        # not under the refline group: unchanged
    zmax = float(np.nanmin(zc)) - gap
    ztop = V[:, 2].max()
    if ztop <= zmax:
        return V, 0.0
    new = math.floor(zmax / lattice) * lattice
    if new - V[:, 2].min() < 0.5:
        return None, "building_part_no_admissible_top_under_refline"
    V2 = V.copy()
    V2[:, 2] = np.minimum(V2[:, 2], new)
    return V2, new - ztop


def underside_min(under: SurfaceIndex, poly) -> float:
    """Exact minimum of the (piecewise linear) underside over a plan polygon: the minimum of a linear function over each
    convex piece (underside triangle x polygon) is at a vertex of the piece, i.e. at a polygon vertex, an underside
    vertex inside the polygon, or an edge crossing. NaN where the polygon touches no underside."""
    if under.tree is None:
        return float("nan")
    ti = under.tree.query(poly, predicate="intersects")
    best = float("inf")
    for t in np.sort(ti):
        piece = shapely.intersection(shapely.polygons(under.P[t, :, :2]), poly)
        if piece.is_empty:
            continue
        q = shapely.get_coordinates(piece)
        best = min(best, float(_plane_z(under.P[t], q).min()))
    return best if np.isfinite(best) else float("nan")


def _plane_z(tri, xy):
    """Height of the plane of one triangle (3, 3) at plan points xy (k, 2)."""
    a, b, c = tri
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    l1 = ((b[1] - c[1]) * (xy[:, 0] - c[0]) + (c[0] - b[0]) * (xy[:, 1] - c[1])) / d
    l2 = ((c[1] - a[1]) * (xy[:, 0] - c[0]) + (a[0] - c[0]) * (xy[:, 1] - c[1])) / d
    return l1 * a[2] + l2 * b[2] + (1 - l1 - l2) * c[2]


def replan_pier(f, under: SurfaceIndex, gap, C=None, exact=False):
    """EDGE-1 bearing policy on the refline underside: head = floor_mm(min underside over the pier top) - gap.
    exact (BRG-4 INV-7): the minimum is taken over the exact top polygon (not only 5 samples), and an INFERRED pier
    whose top polygon overlaps the contact region C with positive area is withdrawn (pier_under_contact): the
    placement rule put it only under an elevated deck, and there the deck touches ground."""
    V = f.verts
    ztop = V[:, 2].max()
    top = np.abs(V[:, 2] - ztop) < 1e-9
    q = V[top, :2]
    pts = np.r_[q, q.mean(0, keepdims=True)]
    u = under.bottom(pts)
    if np.isnan(u).any():
        return None, "pier_no_refline_underside"
    zu = float(u.min())
    if exact:
        poly = shapely.convex_hull(shapely.multipoints(q))
        if poly.geom_type == "Polygon" and poly.area > 1e-9:
            if C is not None and not C.is_empty and f.kind == Kind.INFERRED and \
                    shapely.area(shapely.intersection(poly, C)) > 1e-9:
                return None, "pier_under_contact"
            um = underside_min(under, poly)
            if np.isfinite(um):
                zu = min(zu, um)
    head = math.floor(zu * 1000.0) / 1000.0 - gap
    zbase = V[:, 2].min()
    if head - zbase < 0.5:
        return None, "pier_too_short_under_refline"
    V2 = V.copy()
    V2[top, 2] = head
    return V2, head - ztop


RULES = ("FREE_END_AT_FOREIGN_STRUCTURE", "STRIP_FOLDS_IN_PLAN", "CARVE_ON_CENTRELINE", "APPROACH_DISCONNECTED",
         "DECK_DECK_OVERLAP", "CONTACT_OVER_LEVEL0_PRISM", "DECK_FOOTPRINT_NOT_OWNED", "CARVED_CELL_OWNER_LOST",
         "CONFORM_INTO_FOREIGN", "CONFORM_COLLAPSES_STACK", "GATE_WINDOW")


def _up_union(feats_like):
    polys = []
    for V, T in feats_like:
        if not len(T):
            continue
        Pt = V[np.asarray(T, np.int64)]
        up = _tri_normals_z(Pt) > 1e-9
        if up.any():
            polys.append(shapely.union_all(shapely.polygons(Pt[up][:, :, :2])))
    return shapely.union_all(polys) if polys else shapely.Polygon()


def deck_coverage(site: Site, feats, M: dict, P: Params) -> list:
    """BRG-3b ONE coverage rule: the up-facing footprint of every replaced elevated member must be re-owned by the
    EMITTED deck tops of the group (deck-section strips; an approach is level 0 and never re-owns elevated deck, and a
    row without emitted triangles owns nothing). Bounds: per member, per group, and per uncovered pocket."""
    mem = [(f"{f.source_id}:{f.key}", _up_union([(f.verts, f.tris)])) for f in feats
           if (f.source_id, f.key) in site.replace and len(f.tris)]
    mem = sorted([m for m in mem if not m[1].is_empty and m[1].area > 0], key=lambda m: m[0])
    if not mem:
        return []
    dk = _up_union([Road.strip(M["G"], i0, i1) for i0, i1, kind, *_r in M["sec_rows"] if kind == "deck"])
    basis = str(site.stats.get("width_basis", ""))
    out = []

    def entry(scope, key, area, unc):
        e = {"code": "DECK_FOOTPRINT_NOT_OWNED", "scope": scope, "old_mm2": int(round(area * 1e6)),
             "uncovered_mm2": int(round(unc * 1e6)), "width_basis": basis}
        if key:
            e["with"] = key
        return e
    for key, mp in mem:
        unc = float(shapely.difference(mp, dk).area)
        if unc > P.deck_cover_tol * mp.area:
            out.append(entry("member", key, mp.area, unc))
    old = shapely.union_all([m[1] for m in mem])
    gap = shapely.difference(old, dk)
    if float(gap.area) > P.deck_cover_tol * old.area:
        out.append(entry("group", "", old.area, float(gap.area)))
    for part in shapely.get_parts(shapely.buffer(shapely.buffer(gap, -P.deck_cover_open_m), 0)):
        if part.area > P.deck_cover_hole_m2:
            out.append(entry("pocket", "", old.area, float(part.area)))
    return out


def approach_connectivity(M: dict) -> list:
    """BRG-3b: after carving, the owned cells of every approach section must stay ONE edge-connected strip (the deck
    end cells are never carved, so connected means connected to the deck)."""
    out = []
    G, carved = M["G"], M["carved"]
    for i0, i1, kind, *_r in M["sec_rows"]:
        if kind == "deck" or not carved[i0:i1].any():
            continue
        q = np.stack([G[i0:i1, :-1, :2], G[i0:i1, 1:, :2], G[i0 + 1:i1 + 1, 1:, :2], G[i0 + 1:i1 + 1, :-1, :2]], axis=2)
        U = shapely.union_all(shapely.polygons(q[~carved[i0:i1]]))
        parts = len(shapely.get_parts(U))
        if parts > 1:
            out.append({"code": "APPROACH_DISCONNECTED", "s_mm": mm(M["st"][i0]), "parts": int(parts)})
    return out


def _sorted_register(reg):
    return sorted(reg, key=lambda c: json.dumps(c, sort_keys=True))


def _reject_record(g, reg, evaluated, skipped):
    """Rejected-group record: details in a stable order BEFORE the cap (never feature-order dependent), counts of
    every entry, and which rules were evaluated vs skipped (no valid candidate to evaluate them on)."""
    reg = _sorted_register(reg)
    g["conflicts"] = reg[:20]
    g["n_conflicts"] = len(reg)
    g["conflict_codes"] = dict(sorted({c["code"]: sum(1 for x in reg if x["code"] == c["code"]) for c in reg}.items()))
    ev = [r for r in RULES if r in evaluated]
    g["rules"] = {"evaluated": ev, "skipped": {r: skipped.get(r, "not_applicable") for r in RULES if r not in ev}}
    return g


def stale_crossings(rels, feats, cut_keys) -> tuple:
    """BRG-4 S2: a declared crossing (over passes above under) needs the two features to overlap in plan. A level-0
    feature that the accepted group CUT (cut_keys) may no longer overlap its partner: the declaration then has no
    referent and the exact gate would report CROSSING_WITHOUT_OVERLAP. Such a relation is dropped and declared; any
    relation whose pair still overlaps with positive area (any gate-flat triangle) is kept for the gate to judge.
    -> (kept relations, sorted ['<over>><under>' keys of the dropped ones])."""
    touch = [r for r in rels if r.over in cut_keys or r.under in cut_keys]
    if not touch:
        return rels, []
    need = {r.over for r in touch} | {r.under for r in touch}
    plan = {}
    for f in feats:
        k = (f.source_id, f.key)
        if k in need and not f.lines and len(f.tris):
            Pt = f.verts[np.asarray(f.tris, np.int64)]
            N = np.cross(Pt[:, 1] - Pt[:, 0], Pt[:, 2] - Pt[:, 0])
            num, den = Policy().theta_f_cos2                      # the gate's flat class: stacking is judged on F x F only
            fl = den * N[:, 2] ** 2 >= num * (N * N).sum(1)
            fl &= np.abs(N[:, 2]) > 1e-12
            plan[k] = shapely.union_all(shapely.polygons(Pt[fl][:, :, :2])) if fl.any() else shapely.Polygon()
    drop = []
    for r in touch:
        a, b = plan.get(r.over), plan.get(r.under)
        if a is None or b is None or shapely.area(shapely.intersection(a, b)) <= 1e-9:
            drop.append(r)
    ids = {id(r) for r in drop}
    return [r for r in rels if id(r) not in ids], sorted(f"{r.over[0]}:{r.over[1]}>{r.under[0]}:{r.under[1]}" for r in drop)


def window_gate(before, after, gate) -> dict:
    """Exact ownership gate on the features this site changed or added plus every feature overlapping their bounds.
    gate(list of features) -> report dict (the shipped-quanta gate, compiler/ownership_exact.py)."""
    changed = [f for f in after if not f.lines and (id(f) not in before)]
    if not changed:
        return {"status": "OK", "errors": []}
    allV = np.concatenate([f.verts for f in changed])
    lo, hi = allV[:, :2].min(0) - 5.0, allV[:, :2].max(0) + 5.0
    win = []
    for f in after:
        if f.lines or not len(f.tris):
            continue
        v = f.verts
        if v[:, 0].max() < lo[0] or v[:, 0].min() > hi[0] or v[:, 1].max() < lo[1] or v[:, 1].min() > hi[1]:
            continue
        win.append(f)
    return gate(win)


def integrate(feats, rels, report, sites, SF, P: Params = Params(), crossing_prov=None, gate=None):
    """Replace each accepted site's group by its refline features. Returns (feats, rels, report)."""
    feats = list(feats)
    rep = {"groups": [], "rejected": []}
    for site in sorted(sites, key=lambda s: s.site_id):
        # candidate state is LOCAL: truncation (Road.sections) is made on a private Road, so a rejected attempt cannot
        # change the next attempt's inputs (BRG-3b finding 3)
        site = dc_replace(site, road=copy.copy(site.road))
        road = site.road
        bx = shapely.bounds(shapely.buffer(shapely.linestrings(road.ref.xy(np.linspace(0, road.ref.length, 200))),
                                           60.0))
        others = [f for f in feats if not f.lines and (f.source_id, f.key) not in site.replace
                  and (f.source_id, f.key) not in site.piers]
        ground = SurfaceIndex([(f.verts, f.tris) for f in others if level_of(f) == 0 and not is_banded(f)], bx)
        elev = SurfaceIndex([(f.verts, f.tris) for f in others if level_of(f) >= 1], bx)
        prism = prism_index(others, bx) if P.cell_ownership else None
        trunc = truncate_approaches(site, others, elev, bx, P)
        # ONE conflict register per group: every rule is evaluated (BRG-3), the group is rejected if any fired.
        # Free ends: an approach truncated at a foreign ELEVATED surface (deck-deck junction) leaves an end step
        # that is NOT zero by construction (needs a road-link / junction model). With cell ownership an end at an
        # occupying level <= 0 prism (building, tunnel portal) is a conformed end row (level-0 beyond it is cut and
        # conformed), so it is recorded but does not reject; REF-2 (cell_ownership False) rejected every truncation.
        reg = []
        ev = {"FREE_END_AT_FOREIGN_STRUCTURE"}
        if P.reject_free_ends:
            reg += [{"code": "FREE_END_AT_FOREIGN_STRUCTURE", "side": k, "s_mm": v["s_mm"], "reason": v["reason"]}
                    for k, v in sorted(trunc.items())
                    if not P.cell_ownership or v["reason"] == "non_group_elevated"]
        M = mesh_group(site, ground, elev, P, prism)
        ev.add("STRIP_FOLDS_IN_PLAN")
        if "folds" in M:
            reg.append({"code": "STRIP_FOLDS_IN_PLAN", "cells": M["folds"]})
            rec = _reject_record({"site": site.site_id, "properties": site.stats, "approach_truncation": trunc},
                                 reg, ev, {r: "strip_folds_in_plan: no candidate surface to evaluate on"
                                           for r in RULES})
            rep["rejected"].append(rec)
            continue
        reg += M["carve_problems"]
        reg += approach_connectivity(M)
        ev |= {"CARVE_ON_CENTRELINE", "APPROACH_DISCONNECTED"}
        tops = [Road.strip(M["G"], i0, i1) for i0, i1, *_r in M["sec_rows"]]
        if M["carved"].any():
            tops = [(f.verts, f.tris) for f in group_features(SF, site, M, SurfaceIndex([], (0, 0, 1, 1)))
                    if f.attrs.get("refline_kind") in ("deck", "approach")]
        top_idx = SurfaceIndex(tops, bx)
        reg += conflicts(site, M, feats, top_idx, P)
        ev |= {"DECK_DECK_OVERLAP", "CONTACT_OVER_LEVEL0_PRISM"}
        if P.cell_ownership:
            # every removed elevated plan point must get an emitted deck top as its new owner (no silent loss of deck)
            reg += deck_coverage(site, feats, M, P)
            ev.add("DECK_FOOTPRINT_NOT_OWNED")
        g = {"site": site.site_id, "length_mm": mm(road.ref.length), "stations": int(len(M["st"])),
             "lateral_nodes": int(len(M["fr"])), "slab_runs": len(M["slab_runs"]),
             "contact_mm2": int(round(M["C"].area * 1e6)), "top_mm2": int(round(M["F"].area * 1e6)),
             "plan_max_dev_mm": mm(road.ref.max_dev_m), "properties": site.stats, "lanes": site.lanes,
             "approach_truncation": trunc}
        if M["carved"].any():
            cq = np.stack([M["G"][:-1, :-1, :2], M["G"][:-1, 1:, :2], M["G"][1:, 1:, :2], M["G"][1:, :-1, :2]],
                          axis=2)[M["carved"]]
            g["carve"] = {"cells": int(M["carved"].sum()), "edges": int(M["carve_edges"]),
                          "area_mm2": int(round(shapely.union_all(shapely.polygons(cq)).area * 1e6)),
                          "owners": carve_owners(others, M, bx, P)}
        if reg:
            _reject_record(g, reg, ev, {"CARVED_CELL_OWNER_LOST": "needs the replanned scene (not built after a "
                                        "preflight rejection)", "GATE_WINDOW": "preflight rejection: no candidate "
                                        "scene was built"})
            if not P.cell_ownership:
                for r_ in ("APPROACH_DISCONNECTED", "DECK_FOOTPRINT_NOT_OWNED"):
                    g["rules"]["skipped"].setdefault(r_, "REF-2 rule set")
            rep["rejected"].append(g)
            continue
        new = group_features(SF, site, M, ground)
        # piers of the group: bearing on the refline underside
        und = SurfaceIndex([(f.verts, f.tris) for f in new if f.cls == "bridge_structure"], bx, facing=-1)
        pier_rep = {"replanned": 0, "dropped": {}}
        band_rep = {}
        kept = []
        removed_keys = set()
        old_fp = []
        G_ = M["G"]
        excl = [G_[r, j, :2] for r in M["transition_rows"] for j in (0, G_.shape[1] - 1)]
        conf = Conformer(M["conform_segs"], P.conform_tol_m, exclude=excl)
        pending = []
        cbox = shapely.bounds(M["Ccut"]) if not M["Ccut"].is_empty else (0, 0, -1, -1)
        cut_n, cut_m2, edit_max, conf_n, conf_big = 0, 0.0, 0.0, 0, 0
        cut_results = []                                       # INV-6: (tag, V2, T2, conformed points, their old z)
        for f in feats:
            k = (f.source_id, f.key)
            if k in site.replace:
                removed_keys.add(k)
                if len(f.tris):
                    Pt = f.verts[f.tris]
                    up = _tri_normals_z(Pt) > 1e-9
                    if up.any():
                        old_fp.append(shapely.union_all(shapely.polygons(Pt[up][:, :, :2])))
                continue
            if k in site.piers:
                V2, info = replan_pier(f, und, P.pier_gap_m, M["C"], P.pier_support_rule)
                if V2 is None:
                    pier_rep["dropped"][info] = pier_rep["dropped"].get(info, 0) + 1
                    removed_keys.add(k)
                    continue
                a = dict(f.attrs, top_mm=mm(V2[:, 2].max()), refline_bearing_shift_mm=mm(info),
                         z_rule="refline_bearing")
                kept.append(SF(f.source_id, f.key, f.cls, f.kind, V2, f.tris, a, f.prov.with_step("pier-bearing@1"),
                               f.lines, f.fp, f.assertions))
                pier_rep["replanned"] += 1
                continue
            if is_banded(f):
                V2, info = replan_band(f, [(und, 0.0), (top_idx, P.gap_m + P.slab_min_m)], P.pier_gap_m)
                if V2 is None:
                    band_rep[info] = band_rep.get(info, 0) + 1
                    removed_keys.add(k)
                    continue
                if info:
                    band_rep["lowered"] = band_rep.get("lowered", 0) + 1
                    band_rep["lowered_max_mm"] = max(band_rep.get("lowered_max_mm", 0), -mm(info))
                    a = dict(f.attrs, top_mm=mm(V2[:, 2].max()), refline_band_shift_mm=mm(info))
                    asr = tuple((n_, Kind.INFERRED if n_ == "height" else k_) for n_, k_ in f.assertions)
                    f = SF(f.source_id, f.key, f.cls, meet(k_ for _, k_ in asr) if asr else Kind.INFERRED, V2, f.tris,
                           a, f.prov.with_step("building-under-deck-band@1"), f.lines, f.fp, asr)
                kept.append(f)
                continue
            if f.lines or level_of(f) != 0 or f.cls in NON_CUTTABLE or M["C"].is_empty:
                kept.append(f)
                continue
            r1 = cut_pass1(f.verts, f.tris, M["Ccut"], cbox)
            if r1 is None:
                kept.append(f)
                continue
            pending.append((len(kept), f, r1))
            kept.append(None)
        # canonical corner points (feature borders crossing the refline edge), then pass 2 for every cut feature
        Cb = shapely.boundary(M["Ccut"]) if not M["Ccut"].is_empty else shapely.LineString()
        corners = [corner_points(r1[1], Cb, conf.node, 1e-6) for _, _, r1 in pending]
        bnodes = [G_[r, j, :2] for r in range(G_.shape[0]) for j in (0, G_.shape[1] - 1)] + \
            [G_[r, j, :2] for r in (0, G_.shape[0] - 1) for j in range(G_.shape[1])]
        if M["carved"].any():                  # carve-edge nodes are refline boundary nodes too (BRG-3)
            bnodes += [p[:2] for s_ in M["conform_segs"] for p in s_]
        canon = Canon(np.concatenate(corners) if corners else np.zeros((0, 2)), 1e-6, nodes=bnodes)
        noconf = Conformer(np.zeros((0, 2, 3)), P.conform_tol_m)
        conf_pts = []
        for slot, f, (hit, D, rem) in pending:
            V2, T2, em, nc, cp = cut_pass2(f.verts, f.tris, hit, D, conf if f.cls not in NO_CONFORM else noconf, canon)
            conf_pts.append(cp)
            cut_n += 1
            cut_m2 += rem
            edit_max = max(edit_max, em)
            conf_n += nc
            zo = SurfaceIndex([(f.verts, f.tris)], cbox, 0).top(cp[:, :2]) if len(cp) else np.zeros(0)
            conf_big += int((np.abs(cp[:, 2] - zo) > 0.5).sum()) if len(cp) else 0
            cut_results.append((f"{f.source_id}:{f.key}", V2, T2, cp, zo))
            a = dict(f.attrs, refline_cut_mm2=int(round(rem * 1e6)), refline_conform_max_mm=mm(em),
                     refline_owner=site.site_id)
            asr = tuple((n_, Kind.INFERRED if n_ == "height" and em > 5e-4 else k_) for n_, k_ in f.assertions)
            kind = meet(k_ for _, k_ in asr) if asr else (Kind.INFERRED if em > 5e-4 and f.kind == Kind.OBSERVED
                                                           else f.kind)
            prov = f.prov.with_step("refline-conform@1") if nc else f.prov.with_step("refline-cut@1")
            if len(T2):
                kept[slot] = SF(f.source_id, f.key, f.cls, kind, V2, T2, a, prov, False, None, asr)
            else:
                removed_keys.add((f.source_id, f.key))
        kept = [f for f in kept if f is not None]
        if P.conform_ownership:
            # BRG-4 INV-6: a conformed vertex must not be pushed onto / through another surface (declared, before the gate)
            ev |= {"CONFORM_INTO_FOREIGN", "CONFORM_COLLAPSES_STACK"}
            cc = conform_conflicts(
                [r for r in cut_results if len(r[3])],
                TriSet([(f"{f.source_id}:{f.key}", f.verts, f.tris) for f in others if not f.lines], bx),
                TriSet([(f"{f.source_id}:{f.key}", f.verts, f.tris) for f in kept if not f.lines], bx), P) \
                if any(len(r[3]) for r in cut_results) else []
            if cc:
                _reject_record(g, cc, ev, {"CARVED_CELL_OWNER_LOST": "needs the replanned scene", "GATE_WINDOW":
                                           "preflight rejection: the declared conformance rule precedes the gate"})
                rep["rejected"].append(g)
                continue
        before_ids = {id(f) for f in feats}
        # exact T-junction removal: the conformed corner vertices become vertices of the refline top boundary
        cp_all = np.concatenate(conf_pts) if conf_pts else np.zeros((0, 3))
        if len(cp_all):
            cp_all = np.unique(cp_all, axis=0)
            for i, nf in enumerate(new):
                if nf.attrs.get("refline_kind") in ("deck", "approach"):
                    V2, T2 = insert_on_boundary(nf.verts, nf.tris, cp_all, 1e-6)
                    if len(V2) != len(nf.verts):
                        nf.attrs["refline_inserted_corners"] = int(len(V2) - len(nf.verts))
                        new[i] = SF(nf.source_id, nf.key, nf.cls, nf.kind, V2, T2, nf.attrs, nf.prov, False, None,
                                    nf.assertions)
        ev.add("CARVED_CELL_OWNER_LOST")
        lost = carved_cells_without_owner(M, kept, bx, P) if P.cell_ownership and M["carved"].any() else 0
        if lost:
            # a carved cell is owned by a prism; the prism was dropped / lowered by the replan: nobody owns the cell
            _reject_record(g, [{"code": "CARVED_CELL_OWNER_LOST", "cells": lost,
                                "carved_cells": int(M["carved"].sum())}], ev,
                           {"GATE_WINDOW": "no admissible candidate after replanning"})
            rep["rejected"].append(g)
            continue
        if gate is not None:
            wg = window_gate(before_ids, kept + new, gate)
            if wg["status"] != "OK":
                ev.add("GATE_WINDOW")
                g["rules"] = {"evaluated": [r for r in RULES if r in ev or r == "GATE_WINDOW"], "skipped": {}}
                g["conflicts"] = [{"code": "GATE_WINDOW", "errors": [
                    {"code": e["code"], "owners": [str(o) for o in (e.get("owners") or [])][:2],
                     "geometry": str(e.get("geometry", ""))} for e in wg["errors"][:10]]}]
                g["n_conflicts"] = len(wg["errors"])
                g["conflict_codes"] = {"GATE_WINDOW": 1}
                rep["rejected"].append(g)
                continue
            g["window_gate"] = "OK"
        feats = kept + new
        # relations: drop the ones that reference removed features, derive crossings for the refline slab
        rels = [r for r in rels if r.over not in removed_keys and r.under not in removed_keys]
        cut_keys = {(f.source_id, f.key) for _s, f, _r in pending}
        rels, stale = stale_crossings(rels, feats, cut_keys)
        if stale:
            g["stale_crossings_dropped"] = stale
        if crossing_prov is not None and P.declare_crossings:
            lower = [f for f in feats if not f.lines and level_of(f) == 0 and f.cls not in NON_CUTTABLE + ("road_centerline",)]
            for s in [f for f in new if f.cls == "bridge_structure"]:
                Ps = s.verts[s.tris]
                dn = _tri_normals_z(Ps) < -1e-9
                sfp = shapely.union_all(shapely.polygons(Ps[dn][:, :, :2])) if dn.any() else shapely.Polygon()
                shapely.prepare(sfp)
                for u in sorted(lower, key=lambda x: (x.source_id, x.key)):
                    Pu = u.verts[u.tris]
                    if Pu[:, :, 0].max() < sfp.bounds[0] or Pu[:, :, 0].min() > sfp.bounds[2] or \
                            Pu[:, :, 1].max() < sfp.bounds[1] or Pu[:, :, 1].min() > sfp.bounds[3]:
                        continue
                    pu = shapely.polygons(Pu[:, :, :2])
                    hit = shapely.intersects(pu, sfp)
                    if hit.any() and float(shapely.area(shapely.intersection(pu[hit], sfp)).sum()) > 1.0:
                        rels.append(crossing_prov(s, u))
        old = shapely.union_all(old_fp) if old_fp else shapely.Polygon()
        newfp = shapely.union_all([M["F"]])
        g.update({"replaced_features": len([k for k in removed_keys if k in site.replace]),
                  "old_elevated_mm2": int(round(old.area * 1e6)),
                  "old_not_covered_mm2": int(round(shapely.difference(old, newfp).area * 1e6)) if not old.is_empty else 0,
                  "new_not_old_mm2": int(round(shapely.difference(newfp, old).area * 1e6)) if not old.is_empty else 0,
                  "level0_features_cut": cut_n, "level0_cut_mm2": int(round(cut_m2 * 1e6)),
                  "conformed_vertices": conf_n, "conform_edit_max_mm": mm(edit_max),
                  "conform_edits_over_500mm": conf_big,
                  "piers": pier_rep, "building_parts": band_rep, "features": [f.key for f in new], "joint_gap_segments": M["joint_segments"],
                  "slab_thickness_mm": [mm(M["th"][M["th"] > 0].min()) if (M["th"] > 0).any() else 0,
                                        mm(M["th"].max())]})
        rep["groups"].append(g)
    report = dict(report)
    report["refline"] = rep
    return feats, rels, report
