"""RULES-1: the ONE resolution mechanism for zone rules (research/places/rules1/DESIGN.md sections 3 and 5).

Pure: no I/O, no clock, no randomness, no float in any decision. Containment is exact integer arithmetic on region mm (boundary inclusive).
`RuleSet.value` is the only function that decides which rule value a feature location gets; generator code asks it through
`OsmSceneBuilder.rule` and never walks zones or rules itself.

Precedence (low to high): registry default (absent today) < region params (the `base` handed in) < rules by zone scope < feature ops
(feature ops act on the source tags BEFORE the read site, so a tagged height never reaches these knobs).
Among rules whose zone contains the locator: ascending (zone.order, zone id bytes, rule id bytes); the LAST wins; a table knob applies every
matching entry in that order onto a COPY of the base table."""
from __future__ import annotations


def locator(bounds_m) -> tuple:
    """centre of a footprint's bounding box as integer region mm. `bounds_m` = (minx, miny, maxx, maxy) in metres (the builders' unit).
    Each bound is rounded to integer mm first; the centre is the floor of the midpoint (stated rule, deterministic)."""
    x0, y0, x1, y1 = (int(round(float(v) * 1000.0)) for v in bounds_m)
    return ((x0 + x1) // 2, (y0 + y1) // 2)


def _on_segment(a, b, p) -> bool:
    return (min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])
            and (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) == 0)


def contains(ring: list, p) -> bool:
    """exact: point in simple polygon, boundary inclusive, Python ints (no overflow, no float). Crossing-number with the half-open rule on y."""
    n, inside = len(ring), False
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        if _on_segment(a, b, p):
            return True
        if (a[1] > p[1]) != (b[1] > p[1]):
            # x of the edge at p.y compared exactly: p.x < a.x + (p.y-a.y)*(b.x-a.x)/(b.y-a.y)
            lhs = (p[0] - a[0]) * (b[1] - a[1])
            rhs = (p[1] - a[1]) * (b[0] - a[0])
            if (b[1] > a[1] and lhs < rhs) or (b[1] < a[1] and lhs > rhs):
                inside = not inside
    return inside


def _orient(a, b, c) -> int:
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (v > 0) - (v < 0)


def _segs_touch(a, b, c, d) -> bool:
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if o1 != o2 and o3 != o4:
        return True
    return ((o1 == 0 and _on_segment(a, b, c)) or (o2 == 0 and _on_segment(a, b, d))
            or (o3 == 0 and _on_segment(c, d, a)) or (o4 == 0 and _on_segment(c, d, b)))


def ring_problem(ring: list) -> str | None:
    """None when the open ring is a simple polygon of non-zero area, else the reason. Exact integer test, O(n^2), n <= 256."""
    n = len(ring)
    if len({tuple(p) for p in ring}) != n:
        return "a vertex is repeated"
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        for j in range(i + 1, n):
            c, d = ring[j], ring[(j + 1) % n]
            if j == i + 1 or (i == 0 and j == n - 1):              # neighbours share exactly their common vertex q
                p_, q_, r_ = (a, b, d) if j == i + 1 else (c, a, b)
                if _orient(p_, q_, r_) == 0 and (_on_segment(p_, q_, r_) or _on_segment(q_, r_, p_)):
                    return "two edges overlap"
                continue
            if _segs_touch(a, b, c, d):
                return "the ring crosses or touches itself"
    if sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n)) == 0:
        return "the ring has no area"
    return None


class RawKnobRead(RuntimeError):
    """a zone-scopable parameter was read by something other than the resolver (RULES-3 runtime enforcement; tests install `Trap` values)"""


_TRAP_OPS = ("add radd sub rsub mul rmul truediv rtruediv floordiv rfloordiv mod rmod pow rpow neg pos abs int float index bool len iter "
             "getitem setitem contains lt le gt ge eq ne hash str repr format round trunc ceil floor reversed call enter").split()


class Trap:
    """TEST-ONLY REGRESSION GUARD (not a security boundary: it covers the code paths a test executes; see FIX_NOTES2 residuals). Wrapper of a zone-scopable parameter value. Any use (arithmetic, comparison, indexing, iteration, truth, hashing, str, attribute)
    raises RawKnobRead; `unwrap` (the resolver's `base_value`, the ONLY legitimate reader) returns the value. Copies of the params dict
    (`P.copy()`, `dict(P)`, `{**P}`, an alias, `getattr(self, 'P')`) carry the trap with them, so a second raw reader cannot hide behind a copy."""
    __slots__ = ("_knob", "_value")

    def __init__(self, knob, value):
        object.__setattr__(self, "_knob", knob)
        object.__setattr__(self, "_value", value)

    def __getattr__(self, name):
        raise RawKnobRead(f"raw read of zone-scopable knob {object.__getattribute__(self, '_knob')!r} (attribute {name!r}); read it through OsmSceneBuilder.rule / rule_item")


def _raiser(op):
    def f(self, *a, **k):
        raise RawKnobRead(f"raw read of zone-scopable knob {object.__getattribute__(self, '_knob')!r} (operation {op!r}); read it through OsmSceneBuilder.rule / rule_item")
    return f


for _op in _TRAP_OPS + ["reduce", "reduce_ex", "getstate", "setstate"]:   # RULES-5: pickling / state access exposed the slot value
    setattr(Trap, f"__{_op}__", _raiser(_op))
Trap.__copy__ = lambda self: Trap(object.__getattribute__(self, "_knob"), object.__getattribute__(self, "_value"))       # a copy keeps the wrapper (and so the trap)
Trap.__deepcopy__ = lambda self, memo: Trap(object.__getattribute__(self, "_knob"), object.__getattribute__(self, "_value"))


def trap_params(P: dict, knobs) -> dict:
    """a shallow copy of the region params whose zone-scopable knobs are `Trap`s (tests only)"""
    return {k: (Trap(k, v) if k in knobs else v) for k, v in P.items()}


def base_value(P: dict, knob: str):
    """THE raw read of a zone-scopable parameter (everything else asks the resolver through OsmSceneBuilder.rule / rule_item). Same object and same KeyError as `P[knob]`."""
    v = P[knob]
    return object.__getattribute__(v, "_value") if type(v) is Trap else v


class RuleSet:
    """zones: {id: {"ring": [[x,y]..], "order": int}}; rules: list of rule.set op dicts (already validated against the registry).
    `hits` (feature key -> sorted ids of the rules whose value DECIDED the feature's value and changed it) is the observation the merge reports,
    labels AUTHORED and exempts from the neighbour invariant. A rule that was overridden by a later rule, whose table entry the feature never
    selected, or whose value equals the value without it is NOT a hit (RULES-3 finding 2)."""

    def __init__(self, zones: dict, rules: list):
        self.zones = zones
        self.rules = sorted(rules, key=lambda r: (zones[r["scope"]["zone"]]["order"], r["scope"]["zone"].encode(), r["id"].encode()))
        self.by_knob = {}
        for r in self.rules:
            self.by_knob.setdefault(r["knob"], []).append(r)
        self.hits = {}
        self.points = {}                                      # feature key -> locator it was last resolved at (so reports re-resolve at the same place)
        self._silent = 0

    @classmethod
    def from_ops(cls, ops: list):
        zones = {o["id"]: {"ring": o["geom"]["ring"], "order": o.get("order", 0)} for o in ops if o.get("op") == "zone.set"}
        return cls(zones, [o for o in ops if o.get("op") == "rule.set"])

    def silent(self):
        """context manager: reads inside it decide nothing and record nothing (the 'generated' shadow plan of an edited feature)"""
        rs = self

        class _S:
            def __enter__(self):
                rs._silent += 1

            def __exit__(self, *a):
                rs._silent -= 1
        return _S()

    def matching(self, knob: str, point) -> list:
        """the rules of `knob` whose zone contains `point`, in ascending precedence (last wins)"""
        return [r for r in self.by_knob.get(knob, ()) if contains(self.zones[r["scope"]["zone"]]["ring"], point)]

    def _hit(self, key, rule_id):
        if not self._silent:
            self.hits.setdefault(key, set()).add(rule_id)

    def value(self, knob: str, key: str, point, base):
        """effective value of the SCALAR `knob` for the feature `key` located at `point`; `base` is the region-params value. No matching rule:
        `base`. Matching: the last (highest precedence) rule's value; ONLY that rule can be a hit, and only when its value differs from `base`."""
        if isinstance(base, dict):
            raise TypeError(f"{knob} is a table knob: read it through item()")
        if not self._silent:
            self.points[key] = point
        hit = self.matching(knob, point)
        if not hit or hit[-1]["value"] == base:
            return base
        self._hit(key, hit[-1]["id"])
        return hit[-1]["value"]

    def item(self, knob: str, key: str, point, base: dict, index: str, fallback: str):
        """the table entry `base.get(index, base[fallback])` after the matching rules were applied (later rule wins per entry). The entry SELECTED is the one
        the feature uses: only the winning rule of that entry can be a hit, and only when its value differs from the entry without rules."""
        fb = base[fallback]                                    # same eager KeyError as the old `tab.get(bt, tab["*"])`
        plain = base.get(index, fb)
        if not self._silent:
            self.points[key] = point
        win = {}
        for r in self.matching(knob, point):
            win[r["index"]] = r
        if not win:
            return plain
        tab = dict(base)
        tab.update({i: r["value"] for i, r in win.items()})
        sel = index if index in tab else fallback
        out = tab[sel]
        if sel in win and out != plain:
            self._hit(key, win[sel]["id"])
        return out

    def peek(self, knob: str, key, base):
        """what `value` gave for `key` at its recorded locator, WITHOUT recording a hit (reports); `base` when the key was never resolved"""
        point = self.points.get(key)
        hit = self.matching(knob, point) if point is not None else []
        return hit[-1]["value"] if hit else base

    def explain(self, knob: str, point, base) -> list:
        """every candidate for (knob, point) in precedence order: [(source, value)], lowest first (EDIT-16 EXPLAIN, R1: text only)"""
        out = [("region", base)]
        out += [(r["id"], r["value"] if "index" not in r else {r["index"]: r["value"]}) for r in self.matching(knob, point)]
        return out
