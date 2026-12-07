"""Width provenance (DESIGN_TERR3 3.3): rank order, per-side allocation, same-rank interval selection.  Pure function of the
SET of records (order-independent) and the lane count; never reads slope, DTM or validator results (INV-C8).

rank 1 nvdb_838_kjorebane | 2 nvdb_583_kjorebane | 3 bgt_outline / nvdb_bredde_bru | 4 nvdb_838_dekke_upper_bound (upper bound,
NOT a width: carriageway = lanes x 3.25 clipped to it) | 5 osm_width | 6 default_lanes (INFERRED).
Only ranks 1-3 are exempt from the ground-displacement check; a rank 4/5/6 width always needs D_g (R-TERR3b: an 8 m Dekkebredde
leaves the 6.5 m prior intact and must not bypass the guard).
"""
from __future__ import annotations

from dataclasses import dataclass, field

LANE_PRIOR = 3.25
DISAGREE = 0.5
RANK = {"nvdb_838_kjorebane": 1, "nvdb_583_kjorebane": 2, "bgt_outline": 3, "nvdb_bredde_bru": 3,
        "nvdb_838_dekke_upper_bound": 4, "osm_width": 5}


@dataclass(frozen=True)
class Record:
    id: str
    source: str
    s0: float
    s1: float
    total: float = None
    left: float = None
    right: float = None
    accuracy: float = None

    def __post_init__(self):
        if self.source not in RANK:
            raise ValueError("unknown width source %r" % self.source)
        if self.total is None and (self.left is None or self.right is None):
            raise ValueError("record needs total or both left/right")
        if not self.s1 > self.s0:
            raise ValueError("empty interval")
        object.__setattr__(self, "s0", float(self.s0)); object.__setattr__(self, "s1", float(self.s1))

    def sides(self):
        return (self.left, self.right) if self.left is not None else (self.total / 2.0, self.total / 2.0)

    def sum(self):
        l, r = self.sides()
        return l + r


@dataclass
class WidthRun:
    s0: float
    s1: float
    wl: float
    wr: float
    source: str
    evidence: str
    needs_displacement_check: bool
    record_ids: tuple
    register: list = field(default_factory=list)


def _key(r):
    return (float("inf") if r.accuracy is None else r.accuracy, r.id)


def resolve_width(records, lanes, length, lane_prior=LANE_PRIOR):
    recs = sorted(records, key=lambda r: r.id)
    cuts = sorted({0.0, float(length)} | {min(max(x, 0.0), float(length)) for r in recs for x in (r.s0, r.s1)})
    runs = []
    prior = lanes * lane_prior
    for a, b in zip(cuts, cuts[1:]):
        if b <= a:
            continue
        cov = [r for r in recs if r.s0 <= a and r.s1 >= b]
        by = {}
        for r in cov:
            by.setdefault(RANK[r.source], []).append(r)
        reg = []
        win = None
        for rank in (1, 2, 3):
            if by.get(rank):
                win = sorted(by[rank], key=_key)[0]
                break
        if win is not None:
            others = sorted([r for rk in (1, 2, 3) for r in by.get(rk, []) if r is not win], key=lambda r: (RANK[r.source],) + _key(r))
            for o in others:
                if abs(o.sum() - win.sum()) > DISAGREE:
                    reg.append("OBSERVED_WIDTH_DISAGREEMENT(%s,%s,%.2f)" % (win.id, o.id, abs(o.sum() - win.sum())))
            wl, wr = win.sides()
            runs.append(WidthRun(a, b, wl, wr, win.source, "OBSERVED", False, (win.id,), reg))
        elif by.get(4):
            ub = sorted(by[4], key=lambda r: (r.sum(),) + _key(r))[0]      # tightest upper bound
            ul, ur = ub.sides()
            runs.append(WidthRun(a, b, min(prior / 2.0, ul), min(prior / 2.0, ur), "default_lanes_clipped_to_dekke", "DERIVED",
                                 True, (ub.id,), reg))
        elif by.get(5):
            w = sorted(by[5], key=_key)[0]
            wl, wr = w.sides()
            runs.append(WidthRun(a, b, wl, wr, w.source, "DERIVED", True, (w.id,), reg))
        else:
            runs.append(WidthRun(a, b, prior / 2.0, prior / 2.0, "default_lanes", "INFERRED", True, ("-",), reg))
    merged = []
    for r in runs:
        m = merged[-1] if merged else None
        if m and (m.wl, m.wr, m.source, m.record_ids) == (r.wl, r.wr, r.source, r.record_ids):
            m.s1 = r.s1
            m.register = sorted(set(m.register) | set(r.register))
        else:
            merged.append(r)
    return merged
