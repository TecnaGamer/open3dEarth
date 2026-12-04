"""BRG-1 bridge regression corpus runner (compiler/real/DESIGN_BRG1.md; fixtures: compiler/tests/fixtures_brg1/*.json).

Three layers per fixture:
1. CONTRACT: the fixture's engine-independent bridge record satisfies the BRG-1 quality-level / provenance contract,
   and each deliberately invalid record variant is REJECTED by the checker (fail-first for the contract).
2. INTEGRITY: geometry built from the fixture's design truth on the reference-line mechanism (compiler/real/refline,
   used read-only) PASSES the existing validators (compiler/validate, read-only), and every deliberately invalid
   geometry variant is DETECTED by them (fail-first: the validators can see the defect the case is about).
3. CAPABILITY: what the compiler can do today on the case (refline fit from the fixture's OBSERVATIONS, or the
   delivered REF-2 release report). Unsolved cases are @expectedFailure with the reason; a fix shows up as an
   "unexpected success" and must then be promoted (never weaken the criterion to pass).
Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest compiler.tests.test_brg1   (single thread is enough)
"""
import glob
import hashlib
import json
import os
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler.real.refline.build import fit_surface
from compiler.real.refline.core import RefLine, Road, Spline1D
from compiler.tests.test_validate import grid, prism
from compiler.validate import clearance, continuity, geometry, landing
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY as POL
from compiler.validate import policy as POLMOD

FIX = Path(__file__).resolve().parent / "fixtures_brg1"
DATA = Path(os.environ.get("O3E_DATA", "/home/tecnagamer/open3dearth-data"))
REF2_REL = {"bergen": "out/ref2/bergen/build/releases/*/manifest.json",
            "rotterdam": "out/ref2/rotterdam/build/releases/*/manifest.json"}


def load(name):
    return json.loads((FIX / (name + ".json")).read_text())


def all_fixtures():
    return sorted(p.stem for p in FIX.glob("*.json"))


# =================================================================================================== 1. CONTRACT
BASES = {"measured", "inferred", "procedural", "unknown"}
CONTENT = {"PHYSICAL", "VISUAL_ONLY", "MATERIAL_LEVEL"}
TYPES = {"slab", "girder", "box_girder", "truss", "arch", "cable_stayed", "suspension", "cantilever", "culvert",
         "portal_lid", "retaining", "unknown"}
MOVABLE = {"none", "bascule", "lift", "swing", "other", "unknown"}
TYPE_ROLES = {"cable_stayed": {"pylon", "stay"}, "suspension": {"pylon", "main_cable", "hanger"},
              "arch": {"arch_rib"}, "truss": {"truss_chord"}}
LEVELS = ("L0", "L1", "L2", "L3", "L4")
STRUCTURAL = {"pier", "abutment", "pylon", "stay", "main_cable", "hanger", "arch_rib", "truss_chord", "truss_diagonal",
              "girder", "culvert_barrel"}


def check_record(rec):
    """BRG-1 record contract (DESIGN_BRG1.md section 3). Returns a list of violations (empty = valid)."""
    v = []
    if rec.get("structure_type") not in TYPES:
        v.append("R0 structure_type %r not in taxonomy" % rec.get("structure_type"))
    if rec.get("movable") not in MOVABLE:
        v.append("R0 movable %r" % rec.get("movable"))
    tb = rec.get("structure_type_basis")
    if tb is not None:
        if tb not in BASES:
            v.append("R4 structure_type_basis %r" % tb)
        if tb == "measured" and not rec.get("structure_type_source"):
            v.append("R4 structure_type measured without structure_type_source")
        if tb == "procedural":
            v.append("R4 structure type may never be procedural (no invented structure types)")
        if rec.get("structure_type") == "unknown" and tb != "unknown":
            v.append("R4 unknown type with basis %s" % tb)
        if rec.get("structure_type") != "unknown" and tb == "unknown":
            v.append("R4 type %s claimed with basis unknown" % rec.get("structure_type"))
    props = rec.get("properties", {})
    for k, p in props.items():
        if not isinstance(p, dict) or "basis" not in p or "value" not in p:
            v.append("R1 %s lacks value/basis" % k)
            continue
        if p["basis"] not in BASES:
            v.append("R1 %s basis %r" % (k, p["basis"]))
        if p["basis"] != "unknown" and not p.get("source"):
            v.append("R1 %s basis %s without source" % (k, p["basis"]))
        if (p["basis"] == "unknown") != (p["value"] is None):
            v.append("R1 %s: unknown <=> value null violated" % k)
    roles = {}
    for e in rec.get("elements", []):
        roles.setdefault(e.get("role"), []).append(e)
        if e.get("content_class") not in CONTENT:
            v.append("R3 %s content_class %r" % (e.get("element_id"), e.get("content_class")))
        elif (e["content_class"] == "PHYSICAL") != bool(e.get("collision")):
            v.append("R3 %s: collision must be true iff PHYSICAL" % e.get("element_id"))
        if e.get("basis") not in BASES:
            v.append("R3 %s basis %r" % (e.get("element_id"), e.get("basis")))
    for c in rec.get("conflicts", []):
        if len(c.get("sources", [])) < 2 or not c.get("property") or not c.get("resolution"):
            v.append("R6 conflict entry incomplete")
    lvl = rec.get("quality_level")
    if lvl not in LEVELS:
        return v + ["R2 quality_level %r" % lvl]
    n = LEVELS.index(lvl)
    phys = lambda r: any(e["content_class"] == "PHYSICAL" for e in roles.get(r, []))      # noqa: E731
    basis = lambda k: props.get(k, {}).get("basis", "unknown")                              # noqa: E731
    if n >= 1:
        if not rec.get("carried"):
            v.append("R2/L1 no carried road with s_range")
        for c in rec.get("carried", []):
            if len(c.get("s_range", [])) != 2 or "level" not in c:
                v.append("R2/L1 carried entry incomplete")
        if not phys("deck_top"):
            v.append("R2/L1 no PHYSICAL deck_top")
        for x in rec.get("crossed", []):
            if x.get("required_clearance_m", {}).get("basis", "unknown") == "unknown":
                v.append("R2/L1 crossed %s without a clearance requirement" % x.get("id"))
        if basis("deck_width_m") == "unknown" and rec.get("structure_type") not in ("culvert",):
            pass                       # width may come from the carried road geometry (declared there)
    if n >= 2:
        if basis("support_positions_s_m") not in ("measured", "inferred"):
            v.append("R2/L2 support positions must be measured or inferred from evidence (never procedural)")
        if not (phys("abutment") and phys("pier")):
            v.append("R2/L2 PHYSICAL abutment and pier elements required")
    if n >= 3:
        for k in ("railing_type", "expansion_joints_s_m"):
            if basis(k) == "unknown":
                v.append("R2/L3 %s unknown" % k)
        if "parapet" not in roles and "railing" not in roles:
            v.append("R2/L3 no parapet/railing element")
        need = TYPE_ROLES.get(rec.get("structure_type"), set())
        if not need <= set(roles):
            v.append("R5 %s at L3 lacks %s" % (rec.get("structure_type"), sorted(need - set(roles))))
    if n >= 4:
        for r in STRUCTURAL & set(roles):
            if any(e["basis"] != "measured" for e in roles[r]):
                v.append("R2/L4 structural %s not measured" % r)
    return v


def mutate_record(rec, inv):
    r = json.loads(json.dumps(rec))
    a = inv["args"]
    if inv["op"] == "record":
        path, val = a["set"][:-1], a["set"][-1]
        d = r
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = val
        if "basis_key" in a:
            r[a["basis_key"]] = a["basis"]
    elif inv["op"] == "record_drop_roles":
        r["elements"] = [e for e in r["elements"] if e["role"] not in set(a["roles"])]
    return r


class Contract(unittest.TestCase):
    def test_every_fixture_record_is_valid(self):
        for name in all_fixtures():
            with self.subTest(name):
                self.assertEqual(check_record(load(name)["record"]), [])

    def test_invalid_record_variants_are_rejected(self):
        n = 0
        for name in all_fixtures():
            for inv in load(name).get("invalid", []):
                if inv["op"] in ("record", "record_drop_roles"):
                    n += 1
                    with self.subTest(name + ":" + inv["id"]):
                        self.assertTrue(check_record(mutate_record(load(name)["record"], inv)))
        self.assertGreaterEqual(n, 5)

    def test_generic_contract_violations_are_rejected(self):
        rec = load("cable_stayed_pylon")["record"]
        cases = {
            "procedural supports at L2+": lambda r: r["properties"].__setitem__(
                "support_positions_s_m", {"value": [30, 60, 90], "basis": "procedural", "source": "even spacing"}),
            "visual-only with collision": lambda r: r["elements"].append(
                {"element_id": "x", "role": "lamp", "content_class": "VISUAL_ONLY", "collision": True,
                 "basis": "procedural"}),
            "value with unknown basis": lambda r: r["properties"].__setitem__(
                "railing_type", {"value": "steel", "basis": "unknown"}),
            "over-claimed L4": lambda r: r.__setitem__("quality_level", "L4"),
            "procedural structure type": lambda r: (r.__setitem__("structure_type_basis", "procedural"),
                                                     r.__setitem__("structure_type_source", "rule")),
            "half-specified conflict": lambda r: r["conflicts"].append({"property": "structure_type",
                                                                        "sources": ["osm"], "resolution": "x"}),
        }
        for label, fn in cases.items():
            r = json.loads(json.dumps(rec))
            fn(r)
            with self.subTest(label):
                self.assertTrue(check_record(r), label)


# =================================================================================================== 2. GEOMETRY
def _spline(sv, L, h=2.0, lam=1e-2):
    s, v = np.asarray(sv["s"], float), np.asarray(sv["v"], float)
    k = s <= L + 1e-6
    s, v = np.clip(s[k], 0, L), v[k]
    return Spline1D.fit(s, v, np.ones(len(s)), 0.0, L, min(h, L / 2), lam)


def _rng(key):
    return np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest()[:12], 16))


def observations(fx, rd):
    """Synthetic observations from the design truth: s grid, lateral t list, noise, an unobserved gap, contamination."""
    ref = RefLine(np.asarray(rd["plan"], float), tol_m=0.05)
    L = ref.length
    o = rd["obs"]
    el, xf = _spline(rd["profile"], L), _spline(rd["crossfall"], L, h=5.0)
    s = np.arange(0.0, L + 1e-9, o["ds"])
    S, T = np.meshgrid(s, np.asarray(o["t"], float), indexing="ij")
    S, T = S.ravel(), T.ravel()
    Z = el(S) + xf(S) * T + _rng(fx["id"] + rd["road_id"]).normal(0.0, o["noise_m"], len(S))
    keep = np.ones(len(S), bool)
    if "gap" in o:
        keep &= ~((S > o["gap"][0]) & (S < o["gap"][1]))
    if "contaminate" in o:
        c0, c1, zc = o["contaminate"]
        Z = np.where((S >= c0) & (S <= c1), zc, Z)
    return ref, S[keep], T[keep], Z[keep], el, xf


def make_road(fx, rd, mode="truth", robust_iter=8):
    """Road (compiler/real/refline/core.py) from design truth, or from the fixture's observations with the production
    fit (fit_surface, w = 1/0.05^2, robust 8 IRLS rounds as compiler/real/refline/scene_sites.py)."""
    ref = RefLine(np.asarray(rd["plan"], float), tol_m=0.05)
    L = ref.length
    wl, wr = _spline(rd["wl"], L, h=5.0), _spline(rd["wr"], L, h=5.0)
    zero = Spline1D.fit(np.array([0.0, L]), np.zeros(2), np.ones(2), 0.0, L, L / 2, 1.0)
    secs = [(min(a, L), min(b, L), kind, lev, "%s-%d" % (kind, i)) for i, (a, b, kind, lev) in enumerate(rd["sections"])]
    if mode == "truth":
        return Road(ref, _spline(rd["profile"], L), _spline(rd["crossfall"], L, h=5.0), zero, wl, wr, secs), None
    ref, S, T, Z, el, xf = observations(fx, rd)
    info = {}
    a, b, c = fit_surface(S, T, Z, np.full(len(S), 1 / 0.05 ** 2), 0.0, L, h=5.0, robust_iter=robust_iter, info=info)
    return Road(ref, a, b, c, wl, wr, secs), {"S": S, "T": T, "Z": Z, "truth_el": el, "truth_xf": xf, "info": info}


def _window(s, s0, s1, ramp=5.0):
    """Trapezoid weight: 0 outside [s0, s1], 1 inside, linear 5 m ramps at both ends."""
    return np.clip(np.minimum((s - s0) / ramp, (s1 - s) / ramp), 0.0, 1.0)


def road_features(fx, rd, road, inv=None):
    """Emit section strips (+ slab under elevated sections) on ONE station set; apply a geometry mutation if any."""
    must = sorted({x for sct in road.sections for x in sct[:2]})
    st = road.stations(0.0, road.ref.length, must=must)
    fr = road.lateral_fracs()
    G, T = road.grid(st, fr)
    a = (inv or {}).get("args", {})
    op = (inv or {}).get("op") if a.get("road", rd["road_id"]) == rd["road_id"] else None
    S2 = np.repeat(st[:, None], len(fr), 1)
    if op == "road_dz":
        G[..., 2] += a["dz"]
    elif op == "road_dz_window":
        G[..., 2] += a["dz"] * _window(S2, a["s0"], a["s1"])
    elif op == "flatten_ramp_to":
        w = _window(S2, a["s0"], a["s1"])
        G[..., 2] = G[..., 2] * (1 - w) + a["z"] * w
    out = []
    cls_top = {"road": "road", "rail": "deck_surface"}[rd["class"]]
    for (sa, sb, kind, level, name) in road.sections:
        i0, i1 = int(np.argmin(abs(st - sa))), int(np.argmin(abs(st - sb)))
        Gs = G.copy()
        elevated = kind != "approach"
        if elevated and op == "shift_row" and abs(sa - a["s"]) < 1e-6:
            Gs[i0, :, 2] += a["dz"]
        if elevated and op == "independent_profile":
            Gs[..., 2] += a["dz"]
        if elevated and op == "deck_crossfall":
            Gs[..., 2] += a["dv"] * T
        if not elevated and op == "kink" and abs(sb - a["s"]) < 1e-6:
            Gs[..., 2] += a["slope"] * np.clip(a["s"] - S2, 0.0, 10.0)
        if op == "make_deck" and not elevated:     # a culvert modelled as a short deck: split the road
            j0, j1 = int(np.argmin(abs(st - a["s0"]))), int(np.argmin(abs(st - a["s1"])))
            for (p, q, lv) in ((i0, j0, 0), (j0, j1, 1), (j1, i1, 0)):
                V, Tr = Road.strip(Gs, p, q)
                out.append({"feature_id": "%s/%s/%d" % (rd["road_id"], name, p), "class": "road",
                            "attrs": {"bgt_level": str(lv)}, "V": V, "T": Tr})
            continue
        V, Tr = Road.strip(Gs, i0, i1)
        out.append({"feature_id": "%s/%s" % (rd["road_id"], name), "class": cls_top if elevated else "road",
                    "attrs": {"bgt_level": str(level)}, "V": V, "T": Tr, "_road": rd["road_id"], "_kind": kind})
        if elevated:
            parts = road.slab(Gs, i0, i1, rd.get("slab_max_m", 1.0))
            Vs, Ts, base = [], [], 0
            for V, Tr in parts:
                Vs.append(V), Ts.append(Tr + base)
                base += len(V)
            out.append({"feature_id": "%s/%s#slab" % (rd["road_id"], name), "class": "bridge_structure",
                        "attrs": {"bgt_level": str(level)}, "V": np.concatenate(Vs), "T": np.concatenate(Ts),
                        "_road": rd["road_id"], "_kind": "slab"})
    return out


def under_features(fx, inv=None):
    out = []
    for u in fx.get("under", []):
        xy = np.asarray(u["poly"], float)
        x0, y0 = xy.min(axis=0)
        x1, y1 = xy.max(axis=0)
        V, T = grid(x0, x1, y0, y1, z=u["z"], cell=2.0)
        out.append({"feature_id": "under/" + u["id"], "class": {"rail": "rail", "road": "road", "water": "water",
                                                                 "culvert": "culvert"}[u["class"]],
                    "attrs": {"bgt_level": "0"}, "V": V, "T": T, "_under": u})
    for e in fx.get("elements", []):
        xy = np.asarray(e["poly"], float)
        x0, y0 = xy.min(axis=0)
        x1, y1 = xy.max(axis=0)
        dy = (inv or {}).get("args", {}).get("dy", 0.0) if (inv or {}).get("args", {}).get("element") == e["id"] else 0
        V, T = prism(x0, x1, y0 + dy, y1 + dy, e["z0"], e["z1"])
        out.append({"feature_id": "el/" + e["id"], "class": "bridge_pier" if e["role"] != "deck_top" else "road",
                    "attrs": {"bgt_level": "1" if e["role"] == "deck_top" else "0"}, "V": V, "T": T, "_el": e})
    return out


def build(fx, inv=None, mode="truth", roads_override=None):
    feats, fits = [], {}
    for rd in fx["roads"]:
        road, fit = (roads_override or {}).get(rd["road_id"]) or make_road(fx, rd, mode)
        fits[rd["road_id"]] = (road, fit)
        feats += road_features(fx, rd, road, inv)
    feats += under_features(fx, inv)
    return feats, fits


def scene(feats, relations=()):
    return scene_from_features([{k: v for k, v in f.items() if not k.startswith("_")} for f in feats],
                               relations=relations)


def joint_step(feats):
    r = landing.deck_road_samples(scene(feats), POL)
    return len(r[1]), (float(np.abs(r[1]).max()) if len(r[1]) else 0.0)


def _foot(f):
    return shapely.union_all(shapely.polygons(f["V"][f["T"]][:, :, :2]))


def crossings(fx, feats, pairs):
    """Declared crossing relations: each slab of road `over` over each top surface of `under` that it overlaps in plan
    (a pair with no overlapping piece at all is still declared once, so that it FAILS as 'without plan overlap')."""
    rel = []
    for over, under, req in pairs:
        o = [f for f in feats if f.get("_road") == over and f.get("_kind") == "slab"]
        u = [f for f in feats if (f.get("_road") == under and f.get("_kind") != "slab") or
             f["feature_id"] == "under/" + under]
        hit = [(a, b) for a in o for b in u if _foot(a).intersection(_foot(b)).area > 0]
        for a, b in (hit or [(o[0], u[0])]):
            rel.append({"kind": "crossing", "over": a["feature_id"], "under": b["feature_id"],
                        "min_clearance_mm": int(round(req * 1000)),
                        "relation_id": "%s>%s" % (a["feature_id"], b["feature_id"])})
    sc = scene(feats, rel)
    res = {s["id"]: s for s in clearance.run(sc, POL)}
    rows = [r for r in res["declared_crossings"].get("findings", [])]
    return res, rows


def crossing_pairs(fx):
    if "crossings" in fx["expect"]:
        return [tuple(x) for x in fx["expect"]["crossings"]]
    rel = fx["expect"].get("clearance_rel")
    if not rel:
        return []
    u = next(x for x in fx["under"] if x["id"] == rel)
    return [(fx["roads"][0]["road_id"], rel, u["required_clearance"]["value"])]


def crossing_ok(fx, feats):
    res, rows = crossings(fx, feats, crossing_pairs(fx))
    status = res["declared_crossings"]["status"]
    return status, res


def envelope_intrusion(feats, height):
    """max height of a PHYSICAL member top above the carriageway inside the deck plan (validator min_separation over
    plan-overlap pieces; None = no plan overlap = envelope free)."""
    sc = scene(feats)
    deck = [i for i, f in enumerate(feats) if f.get("_kind") in ("deck", "approach_elevated")]
    worst = None
    for i, f in enumerate(feats):
        if "_el" not in f:
            continue
        top = np.flatnonzero((sc.S == i) & sc.up_mask(POL))
        dt = np.flatnonzero(np.isin(sc.S, deck) & sc.up_mask(POL))
        m, _, _ = clearance.min_separation(sc, top, dt)
        if m is not None and m > -height:
            worst = m if worst is None else max(worst, m)
    return worst


def culvert_rule(feats):
    """BRG-1 rule: a culvert carries the road at grade; nothing elevated and no slab may be emitted for it."""
    return [f["feature_id"] for f in feats if f["attrs"].get("bgt_level", "0") != "0" or f["class"] == "bridge_structure"]


GEOM_FIXTURES = [n for n in all_fixtures() if not n.startswith("real_")]


class Integrity(unittest.TestCase):
    """Design-truth geometry passes; each deliberately invalid geometry variant is detected (fail-first)."""

    def _check(self, fx, feats):
        """-> dict of failures (empty = valid) using compiler/validate."""
        bad = {}
        n, mx = joint_step(feats)
        if mx > POL.step_max_m:
            bad["joint_step_m"] = mx
        res = {s["id"]: s for s in continuity.run(scene(feats), POL)}
        for k in ("bridge_end_steps", "road_road_steps", "elevated_internal_steps"):
            if res[k]["status"] == "FAIL":
                bad[k] = res[k]["measured"]
        g = {s_["id"]: s_ for s_ in geometry.run(scene(feats), POL)}
        if g["self_overlap_2p5d"]["status"] == "FAIL":
            bad["self_overlap_2p5d"] = g["self_overlap_2p5d"]["measured"]
        if crossing_pairs(fx):
            st, _ = crossing_ok(fx, feats)
            if st != "PASS":
                bad["declared_crossings"] = st
        if fx["expect"].get("envelope_free"):
            w = envelope_intrusion(feats, fx["expect"]["envelope_height_m"])
            if w is not None:
                bad["envelope_intrusion_m"] = w
        if fx["expect"].get("no_elevated_surface") and culvert_rule(feats):
            bad["culvert_rule"] = culvert_rule(feats)
        return bad

    def test_valid_truth_passes(self):
        for name in GEOM_FIXTURES:
            fx = load(name)
            if name == "ramp_merge_on_deck":       # the valid merge needs a junction model (capability)
                continue
            with self.subTest(name):
                feats, _ = build(fx)
                self.assertEqual(self._check(fx, feats), {})

    def test_invalid_geometry_is_detected(self):
        n = 0
        for name in GEOM_FIXTURES:
            fx = load(name)
            for inv in fx.get("invalid", []):
                if inv["op"].startswith("record") or inv["op"] == "use_raw_obs":
                    continue
                n += 1
                with self.subTest(name + ":" + inv["id"]):
                    feats, _ = build(fx, inv)
                    bad = self._check(fx, feats)
                    if name == "ramp_merge_on_deck":
                        # compiler/validate (geometry self_overlap_2p5d is per feature; continuity sees no joint
                        # between overlapping decks) does not flag it (see test_validate_sees_same_level_deck_overlap);
                        # the in-test plan-overlap measure does
                        self.assertGreater(_same_level_overlap(feats), 0.0)
                    else:
                        self.assertTrue(bad, "%s not detected" % inv["id"])

    @unittest.expectedFailure
    def test_validate_sees_same_level_deck_overlap(self):
        """REASON (LOCAL-MEASURED): two deck features overlapping in plan at the same level (naive ramp merge, 435 m2,
        0 mm and 0.3 m separation) pass compiler/validate geometry + continuity: self_overlap_2p5d checks within a
        feature only. In releases the exact ownership gate (compiler/ownership_exact.py) is the authority
        (DOUBLE_OWNERSHIP, as REF-2 DECK_DECK_OVERLAP); not exercised here."""
        fx = load("ramp_merge_on_deck")
        feats, _ = build(fx, fx["invalid"][0])
        self.assertTrue(self._check(fx, feats))
        self.assertGreaterEqual(n, 10)

    def test_dem_contamination_detected_without_robust_fit(self):
        fx = load("dem_filled_underpass")
        rd = fx["roads"][0]
        _, fit = make_road(fx, rd, "obs", robust_iter=0)
        road, _ = make_road(fx, rd, "obs", robust_iter=0)
        s = np.linspace(53, 67, 29)
        self.assertGreater(float(np.abs(road.elev(s) - fit["truth_el"](s)).max()), fx["expect"][
            "under_truth_residual_max_m"])


def truth_residual_p95(road, fit, s0, s1):
    """p95 |fitted surface - design truth| over the carriageway between s0 and s1 (the observations are noisy; the
    invariant is about the reconstructed surface, REF-1 gate deck p95 <= 10 mm)."""
    s = np.linspace(s0, s1, 201)
    S, T = np.meshgrid(s, np.linspace(-3.0, 3.0, 7), indexing="ij")
    S, T = S.ravel(), T.ravel()
    truth = fit["truth_el"](S) + fit["truth_xf"](S) * T
    return float(np.percentile(np.abs(road.z(S, T) - truth), 95))


def _same_level_overlap(feats):
    tops = [f for f in feats if f.get("_kind") == "deck"]
    polys = []
    for f in tops:
        P = f["V"][f["T"]][:, :, :2]
        polys.append((f["attrs"]["bgt_level"], f["_road"], shapely.union_all(shapely.polygons(P))))
    area = 0.0
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            if polys[i][0] == polys[j][0] and polys[i][1] != polys[j][1]:
                area += polys[i][2].intersection(polys[j][2]).area
    return area


# =================================================================================================== 3. CAPABILITY
def ref2_report(region):
    hits = sorted(glob.glob(str(DATA / REF2_REL[region])))
    if not hits:
        return None
    return json.loads(Path(hits[0]).read_text())["scene"]["report"]["refline"]


class Capability(unittest.TestCase):
    # ---- solved
    def test_curved_banked_deck_from_observations(self):
        fx = load("curved_banked_deck")
        rd = fx["roads"][0]
        road, fit = make_road(fx, rd, "obs")
        feats, _ = build(fx, roads_override={"main": (road, fit)})
        n, mx = joint_step(feats)
        self.assertGreater(n, 10)
        self.assertLessEqual(mx, fx["expect"]["joint_step_max_m"] + 1e-9)
        self.assertLessEqual(truth_residual_p95(road, fit, 40, 140), fx["expect"]["truth_residual_p95_max_m"])

    @unittest.expectedFailure
    def test_curved_banked_crossfall_recovery(self):
        """REASON (LOCAL-MEASURED): crossfall b(s) recovered to 3.3 permille max (target 3.0) from three lateral
        observation lines with 10 mm noise; accuracy limit of the observation design / b penalty, recorded."""
        fx = load("curved_banked_deck")
        road, fit = make_road(fx, fx["roads"][0], "obs")
        s = np.linspace(40, 140, 101)
        self.assertLessEqual(float(np.abs(road.xfall(s) - fit["truth_xf"](s)).max()), fx["expect"]["crossfall_err_max"])

    def test_varying_width_deck(self):
        fx = load("varying_width_deck")
        rd = fx["roads"][0]
        road, fit = make_road(fx, rd, "obs")
        feats, _ = build(fx, roads_override={"main": (road, fit)})
        self.assertLessEqual(joint_step(feats)[1], 1e-9)
        s = np.linspace(0, road.ref.length, 161)
        truth = 3.5 + 3.5 / (1 + np.exp(-(s - 80) / 12.0))
        self.assertLessEqual(float(np.abs(road.wl(s) - truth).max()), fx["expect"]["width_err_max_m"])
        self.assertLessEqual(truth_residual_p95(road, fit, 30, 130), fx["expect"]["truth_residual_p95_max_m"])

    def test_stacked_levels_along_one_ramp(self):
        fx = load("stacked_levels_along_ramp")
        feats, _ = build(fx)
        lv = sorted({(f["feature_id"], f["attrs"]["bgt_level"]) for f in feats if f.get("_road") == "ramp"
                     and f.get("_kind") == "deck"})
        self.assertEqual([x[1] for x in lv], ["3", "2", "1"])
        self.assertEqual(crossing_ok(fx, feats)[0], "PASS")

    def test_real_nonnekloppen_profile_from_nvdb_z(self):
        fx = load("real_bergen_nonnekloppen")
        xyz = np.asarray(fx["nvdb"]["centreline_xyz"], float)
        ref = RefLine(xyz[:, :2], tol_m=0.05)
        s, t = ref.st(xyz[:, :2])
        a, b, c = fit_surface(s, t, xyz[:, 2], np.full(len(s), 1 / 0.05 ** 2), 0.0, ref.length, h=5.0, robust_iter=8)
        self.assertLessEqual(float(np.abs(a(s) + b(s) * t + c(s) * t * t - xyz[:, 2]).max()), 0.05)
        self.assertEqual(fx["record"]["structure_type"], "box_girder")
        rep = ref2_report("bergen")
        if rep is None:
            self.skipTest("REF-2 Bergen release not on disk")
        self.assertIn("bru703759791", [g["features"][0].split("#")[0] for g in rep["groups"]])

    def test_approach_grade_break_from_observations(self):
        fx = load("approach_grade_break")
        rd = fx["roads"][0]
        road, fit = make_road(fx, rd, "obs")
        s = np.linspace(0, road.ref.length, 881)
        err = float(np.abs(road.elev(s) - fit["truth_el"](s)).max())
        self.assertLessEqual(err, fx["expect"]["truth_residual_max_m"])

    @unittest.expectedFailure
    def test_dem_filled_underpass_robust_fit(self):
        """REASON (LOCAL-MEASURED): the single-source robust fit follows a contiguous contaminated block (6.26 m);
        needs class-level rejection or deck-footprint masking before the fit."""
        fx = load("dem_filled_underpass")
        rd = fx["roads"][0]
        road, fit = make_road(fx, rd, "obs")
        s = np.linspace(0, road.ref.length, 241)
        self.assertLessEqual(float(np.abs(road.elev(s) - fit["truth_el"](s)).max()),
                             fx["expect"]["under_truth_residual_max_m"])

    # ---- unsolved (expected failures, reasons in the fixture's capability.reason)
    @unittest.expectedFailure
    def test_ramp_merge_needs_junction_model(self):
        """REASON: no road-link / junction model; two references overlap at the same level (REF-2
        DECK_DECK_OVERLAP)."""
        fx = load("ramp_merge_on_deck")
        feats, _ = build(fx)
        self.assertEqual(_same_level_overlap(feats), 0.0)

    @unittest.expectedFailure
    def test_clearance_kept_when_span_unobserved(self):
        """REASON: the profile fit has no hard clearance (inequality) constraint; Spline1D pins are equalities and
        fit_surface is unconstrained, so an unobserved span is penalty-interpolated below the rail envelope."""
        fx = load("road_over_rail_sparse_obs")
        road, fit = make_road(fx, fx["roads"][0], "obs")
        feats, _ = build(fx, roads_override={"main": (road, fit)})
        self.assertEqual(crossing_ok(fx, feats)[0], "PASS")

    @unittest.expectedFailure
    def test_rail_deck_owner_and_grade_policy(self):
        """REASON: no rail reference-line owner (BGT spoor = polygons) and no rail grade policy in validate."""
        self.assertIn("rail", POLMOD.TRAVEL)
        self.assertTrue(hasattr(POL, "rail_grade_max"))

    @unittest.expectedFailure
    def test_navigational_clearance_over_water(self):
        """REASON: validate/clearance.py navigational_clearance is NOT_CHECKED (no policy, no fairway source)."""
        fx = load("bridge_over_water")
        feats, _ = build(fx)
        st, res = crossing_ok(fx, feats)
        self.assertEqual(st, "PASS")                                   # the declared crossing itself passes
        self.assertEqual(res["navigational_clearance"]["status"], "PASS")

    def _support_verdict(self, fx, keep_members):
        feats, _ = build(fx)
        if not keep_members:
            feats = [f for f in feats if "_el" not in f]
        res = {s["id"]: s for s in clearance.run(scene(feats), POL)}
        return res["bridge_support"]["status"], res["bridge_support"]["measured"].get("max_unsupported_span_m")

    @unittest.expectedFailure
    def test_cable_stayed_load_path_seen_by_validator(self):
        """REASON (LOCAL-MEASURED): bridge_support counts only bearing piers + abutment joints; deleting pylons/stays
        does not change the verdict (both FAIL, unsupported span 180 m: the slab cluster gets no recognised support
        either way). No load-path model for stays, hangers, arches, trusses (BRG-2)."""
        fx = load("cable_stayed_pylon")
        self.assertNotEqual(self._support_verdict(fx, True), self._support_verdict(fx, False))

    @unittest.expectedFailure
    def test_arch_load_path_seen_by_validator(self):
        """REASON: as above, for arch ribs / hangers."""
        fx = load("tied_arch")
        self.assertNotEqual(self._support_verdict(fx, True), self._support_verdict(fx, False))

    @unittest.expectedFailure
    def test_culvert_is_represented(self):
        """REASON: the Bergen release keeps culvert roads at grade (bridges_not_emitted 'never_clears_ground (Bru i
        fylling)') but emits no culvert / passage feature: no culvert class exists in validate.policy."""
        classes = set(POLMOD.WALKABLE) | set(POLMOD.PRISMS) | set(POLMOD.TRAVEL) | set(POLMOD.ELEVATED_CLASSES)
        self.assertIn("culvert", classes)

    @unittest.expectedFailure
    def test_real_viaduct_next_to_tunnel_portal_owned(self):
        """REASON: REF-2 rejects Nygardstangen viad V (FREE_END_AT_FOREIGN_STRUCTURE): no bridge/tunnel boundary or
        road-link owner."""
        rep = ref2_report("bergen")
        if rep is None:
            raise AssertionError("REF-2 Bergen release not on disk (treated as not solved)")
        acc = [g["features"][0].split("#")[0] for g in rep["groups"]]
        self.assertIn("bru272321376", acc)

    @unittest.expectedFailure
    def test_real_erasmusbrug_owned_and_typed(self):
        """REASON: REF-2 GATE_WINDOW rejection (R2-05 building parts under the south ramp); structure type and the
        movable span are unobserved in every on-disk source."""
        fx = load("real_rotterdam_erasmusbrug")
        rep = ref2_report("rotterdam")
        if rep is None:
            raise AssertionError("REF-2 Rotterdam release not on disk (treated as not solved)")
        self.assertTrue(rep["groups"])
        self.assertNotEqual(fx["record"]["structure_type"], "unknown")


class RealDerivedConsistency(unittest.TestCase):
    def test_portal_lid_over_tunnel_bore(self):
        """Real NVDB data: the Floyfjell sor portal lid lies above the Floyfjellstunnelen N bore start (cover >=
        expected), i.e. the lid is a structure OVER the road, not a road landing (scene_no.py rule)."""
        fx = load("real_bergen_viaduct_portal")
        lid = np.asarray(fx["nvdb"]["portal_lid"]["xyz"], float)
        bore = np.asarray(fx["nvdb"]["tunnel"]["xyz_first6"], float)
        line = shapely.LineString(bore[:, :2])
        near = [p for p in lid if line.distance(shapely.Point(p[:2])) < 10.0]
        self.assertTrue(near)
        for p in near:
            zb = bore[np.argmin(np.hypot(*(bore[:, :2] - p[:2]).T)), 2]
            self.assertGreater(p[2] - zb, fx["expect"]["lid_over_bore_cover_min_m"])

    def test_erasmusbrug_pc1_profile_is_continuous(self):
        fx = load("real_rotterdam_erasmusbrug")
        a = np.asarray(fx["pc1"]["a_m"], float)
        g = np.diff(a) / fx["pc1"]["h"]
        self.assertLess(float(np.abs(g).max()), 0.08)           # grades on the observed profile
        self.assertLess(float(np.abs(np.diff(g)).max()), 0.05)  # no grade break above the validator limit


if __name__ == "__main__":
    unittest.main()
