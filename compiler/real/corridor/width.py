"""Width provenance (DESIGN_TERR3 3.3), resolved PER SIDE (TERR-3-S1a-2).  Pure function of the SET of records and the lane
count; never reads slope, DTM or validator results (INV-C8).

rank 1 nvdb_838_kjorebane | 2 nvdb_583_kjorebane | 3 bgt_outline (OBSERVED) / nvdb_bredde_bru (DERIVED) |
4 nvdb_838_dekke_upper_bound (upper bound, NOT a width: side = min(lane prior / 2, side bound)) | 5 osm_width (DERIVED) |
6 default_lanes (INFERRED).
Rules (one each):
  * identity: identical duplicates collapse; records sharing an id with different content are ALL dropped and registered
    (WIDTH_RECORD_ID_CONFLICT over their stations) -> order independent;
  * direction: a record digitised against the route (reversed=True) has its sides swapped before anything else;
  * sides: explicit side; else total - other explicit side; else total / 2 (allocation 'symmetric_split'); a record that
    gives only one side leaves the other side to the next rank (partial record); left + right != total is rejected;
  * per side, first rank with a value wins; same rank: best accuracy (None last), then id; rank-4 bound = min over records;
  * exemption from D_g: evidence OBSERVED only (ranks 1, 2, bgt_outline).  DERIVED (bru, Dekke, osm) and INFERRED need D_g
    (stricter than DESIGN_TERR3 rev 2 '<= rank 5', see DESIGN_VERIFY.md);
  * disagreement between OBSERVED records: |d side| > 0.5 m on a side or |d total| > 0.5 m, registered with its stations.
Runs are maximal unions of elementary intervals with identical resolution; register entries carry their own s0/s1.

TERR-3-S1a-3 (R-TERR3d): widths and stations are snapped once to the 2^-17 m lattice (kernel.snap), so there is no -0.0 and
sums are exact; a side derived as total - other must be >= 0 exactly (else the record is rejected); side EVIDENCE follows the
actual per-side placement: a symmetric split of a total is INFERRED whatever the source (only the total was observed, not
where it lies); WIDTH_RECORD_ID_CONFLICT is registered only over the stations of the conflicting records themselves.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import kernel as K

LANE_PRIOR = 3.25
DISAGREE = 0.5
TOL_SUM = 1e-3
RANK = {"nvdb_838_kjorebane": 1, "nvdb_583_kjorebane": 2, "bgt_outline": 3, "nvdb_bredde_bru": 3,
        "nvdb_838_dekke_upper_bound": 4, "osm_width": 5}
EVIDENCE = {"nvdb_838_kjorebane": "OBSERVED", "nvdb_583_kjorebane": "OBSERVED", "bgt_outline": "OBSERVED",
            "nvdb_bredde_bru": "DERIVED", "nvdb_838_dekke_upper_bound": "DERIVED", "osm_width": "DERIVED"}
_ORDER = {"INFERRED": 0, "DERIVED": 1, "OBSERVED": 2}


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
    reversed: bool = False

    def __post_init__(self):
        if self.source not in RANK:
            raise ValueError("unknown width source %r" % self.source)
        if self.total is None and self.left is None and self.right is None:
            raise ValueError("record needs total, left or right")
        if not self.s1 > self.s0:
            raise ValueError("empty interval")
        for name in ("total", "left", "right", "accuracy", "s0", "s1"):
            v = getattr(self, name)
            if v is not None:
                object.__setattr__(self, name, K.to_m(K.snap(v)))          # lattice value: exact sums, never -0.0
        for v in (self.total, self.left, self.right):
            if v is not None and not v >= 0:
                raise ValueError("negative width")
        if not self.s1 > self.s0:
            raise ValueError("empty interval after snapping")
        if None not in (self.total, self.left, self.right) and abs(self.left + self.right - self.total) > TOL_SUM:
            raise ValueError("left + right != total")
        if self.total is not None and (self.left is None) != (self.right is None):
            if (self.left if self.left is not None else self.right) > self.total:      # exact on the lattice
                raise ValueError("side exceeds total (derived side would be negative)")

    def side(self, k):
        """(value, allocation) on route side k in ('left', 'right') after direction normalisation; (None, '') if absent."""
        l, r = (self.right, self.left) if self.reversed else (self.left, self.right)
        mine, other = (l, r) if k == "left" else (r, l)
        if mine is not None:
            return float(mine), "explicit"
        if self.total is not None and other is not None:
            return K.to_m(K.snap(self.total) - K.snap(other)), "total_minus_other"
        if self.total is not None:
            return K.to_m(round(K.Fr(K.snap(self.total), 2))), "symmetric_split"
        return None, ""

    def total_width(self):
        l, r = self.side("left")[0], self.side("right")[0]
        return None if l is None or r is None else K.to_m(K.snap(l) + K.snap(r))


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
    side_source: tuple = None
    side_evidence: tuple = None
    side_needs: tuple = None
    allocation: tuple = None

    def key(self):
        return (self.wl, self.wr, self.side_source, self.side_evidence, self.side_needs, self.record_ids, self.allocation)


def _ev(r, alloc):
    """Evidence of ONE side's placement: a symmetric split only knows the total, so the side placement is INFERRED."""
    return "INFERRED" if alloc == "symmetric_split" else EVIDENCE[r.source]


def _acc(r):
    return (float("inf") if r.accuracy is None else r.accuracy, r.id)


def _clean(records):
    """Collapse identical duplicates; drop every record of an id with conflicting content (and report them)."""
    by = {}
    for r in records:
        by.setdefault(r.id, set()).add(r)
    keep, conflicts = [], []
    for k in sorted(by):
        rs = by[k]
        if len(rs) == 1:
            keep.append(next(iter(rs)))
        else:
            conflicts.append((k, tuple(sorted({(r.s0, r.s1) for r in rs}))))
    return keep, conflicts


def _resolve_side(cov, k, prior):
    for rank in (1, 2, 3):
        c = sorted((r for r in cov if RANK[r.source] == rank and r.side(k)[0] is not None), key=_acc)
        if c:
            v, alloc = c[0].side(k)
            return v, c[0].source, _ev(c[0], alloc), c[0].id, alloc
    ub = [(r.side(k)[0], r.id) for r in cov if RANK[r.source] == 4 and r.side(k)[0] is not None]
    if ub:
        v, rid = min(ub)
        return K.to_m(min(K.snap(prior / 2.0), K.snap(v))), "default_lanes_clipped_to_dekke", "DERIVED", rid, "upper_bound"
    c = sorted((r for r in cov if RANK[r.source] == 5 and r.side(k)[0] is not None), key=_acc)
    if c:
        v, alloc = c[0].side(k)
        return v, c[0].source, _ev(c[0], alloc), c[0].id, alloc
    return K.to_m(K.snap(prior / 2.0)), "default_lanes", "INFERRED", "-", "lane_prior"


def resolve_width(records, lanes, length, lane_prior=LANE_PRIOR):
    recs, id_conflicts = _clean(records)
    L = K.to_m(K.snap(length))
    cuts = sorted({0.0, L} | {min(max(x, 0.0), L) for r in recs for x in (r.s0, r.s1)}
                  | {min(max(x, 0.0), L) for _, iv in id_conflicts for ab in iv for x in ab})
    prior = lanes * lane_prior
    runs = []
    for a, b in zip(cuts, cuts[1:]):
        if b <= a:
            continue
        cov = [r for r in recs if r.s0 <= a and r.s1 >= b]
        res = {k: _resolve_side(cov, k, prior) for k in ("left", "right")}
        reg = [{"code": "WIDTH_RECORD_ID_CONFLICT", "id": i, "side": "both", "s0": a, "s1": b}
               for i, iv in id_conflicts if any(c0 <= a and c1 >= b for c0, c1 in iv)]
        obs = [r for r in cov if EVIDENCE[r.source] == "OBSERVED"]
        win = {k: res[k][3] for k in res}
        for o in sorted(obs, key=lambda r: r.id):
            for k in ("left", "right"):
                if EVIDENCE.get(res[k][1]) == "OBSERVED" and o.id != win[k] and o.side(k)[0] is not None:   # source class
                    dlt = abs(o.side(k)[0] - res[k][0])
                    if dlt > DISAGREE:
                        reg.append({"code": "OBSERVED_WIDTH_DISAGREEMENT", "side": k, "ids": (win[k], o.id),
                                    "delta": round(dlt, 6), "s0": a, "s1": b})
            if EVIDENCE.get(res["left"][1]) == EVIDENCE.get(res["right"][1]) == "OBSERVED" and o.total_width() is not None \
                    and o.id not in win.values():
                dlt = abs(o.total_width() - (res["left"][0] + res["right"][0]))
                if dlt > DISAGREE:
                    reg.append({"code": "OBSERVED_WIDTH_DISAGREEMENT", "side": "total",
                                "ids": ("+".join(sorted(set(win.values()))), o.id), "delta": round(dlt, 6), "s0": a, "s1": b})
        (wl, sl, el, il, al), (wr, sr, er, ir, ar) = res["left"], res["right"]
        ev = min((el, er), key=_ORDER.get)
        runs.append(WidthRun(a, b, wl, wr, sl if sl == sr else "%s|%s" % (sl, sr), ev, el != "OBSERVED" or er != "OBSERVED",
                             tuple(sorted({il, ir})), reg, (sl, sr), (el, er), (el != "OBSERVED", er != "OBSERVED"), (al, ar)))
    merged = []
    for r in runs:
        m = merged[-1] if merged else None
        if m and m.key() == r.key() and m.s1 == r.s0:
            m.s1 = r.s1
            m.register = m.register + r.register
        else:
            merged.append(r)
    for m in merged:                         # join register entries that continue across elementary intervals
        ents = []
        for e in sorted(m.register, key=lambda e: (e["code"], e["side"], str(e.get("ids", e.get("id"))), e["s0"])):
            p = ents[-1] if ents else None
            if p and {k: v for k, v in p.items() if k not in ("s0", "s1")} == {k: v for k, v in e.items() if k not in ("s0", "s1")} \
                    and p["s1"] == e["s0"]:
                p["s1"] = e["s1"]
            else:
                ents.append(dict(e))
        m.register = sorted(ents, key=lambda e: (e["s0"], e["code"], e["side"], str(e.get("ids", e.get("id")))))
    return merged
