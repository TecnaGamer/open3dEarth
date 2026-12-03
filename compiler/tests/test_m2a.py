"""M2-a tests: observed deck heights (PC-1 fits), continuous bridge ends, property-level provenance.

Synthetic tests always run. The Rotterdam scene test builds the scene once (about 2-3 min) and is skipped if data are
absent. Run: <venv python> -I -B -m unittest compiler.tests.test_m2a
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler.adapters import AdapterError
from compiler.observations import Kind, Observation, ProvenanceError

REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.environ.get("O3E_DATA_ROOT", "/home/tecnagamer/open3dearth-data"))
REGION = REPO / "compiler" / "real" / "regions" / "rotterdam_slice1.json"
FITS = DATA_ROOT / "derived" / "pointcloud" / "rotterdam_slice1" / "deck_fits.json"
HAVE_DATA = (DATA_ROOT / "raw" / "bgt" / "rotterdam_slice1" / "wegdeel.geojson").exists() and FITS.exists()
TOL_MM = 50          # landing step tolerance = the gate's coincidence band T (DEFAULT_POLICY.coincide_mm)


def _feat(key, cls, x0, x1, z0, z1, level, functie="rijbaan lokale weg", w=6.0):
    """A strip x in [x0, x1], y in [0, w] with z linear in x from z0 to z1 (two triangles per metre)."""
    from compiler.real.scene import SceneFeature
    from compiler.observations import Provenance
    xs = np.linspace(x0, x1, int(round(abs(x1 - x0))) + 1)
    v, t = [], []
    for k, x in enumerate(xs):
        z = z0 + (z1 - z0) * (x - x0) / (x1 - x0)
        v += [(x, 0.0, z), (x, w, z)]
        if k:
            a, b, c, d = 2 * k - 2, 2 * k - 1, 2 * k, 2 * k + 1
            t += [(a, c, d), (a, d, b)]
    prov = Provenance("nl.bgt.wegdeel", "t", "t", "t", "CC0-1.0", "BGT", ("bgt-ogc@1",), ("nl.bgt@1",))
    return SceneFeature("nl.bgt.wegdeel", key, cls, Kind.INFERRED, np.array(v), np.array(t, np.int64),
                        {"bgt_level": level, "src_functie": functie}, prov)


class TestBridgeEndMeasure(unittest.TestCase):
    def test_step_above_tolerance_detected(self):
        """Fail-first: an M1-style deck end 0.3 m above the approach road (the old min_gap clamp) is detected."""
        from compiler.real.continuity import bridge_end_steps
        road = _feat("road", "road", -10.0, 0.0, 1.0, 1.0, 0)
        deck = _feat("deck", "road", 0.0, 20.0, 1.3, 2.3, 1)
        r = bridge_end_steps([road, deck], landing_points=[[0.0, 3.0]])
        self.assertEqual(r["n_landing_ends"], 1)
        self.assertGreater(r["landing_max_abs_step_mm"], TOL_MM)
        self.assertAlmostEqual(r["landing_max_abs_step_mm"], 300, delta=10)

    def test_continuous_end_passes(self):
        from compiler.real.continuity import bridge_end_steps
        road = _feat("road", "road", -10.0, 0.0, 1.0, 1.0, 0)
        deck = _feat("deck", "road", 0.005, 20.0, 1.0, 2.0, 1)       # 5 mm joint, deck starts at road height
        r = bridge_end_steps([road, deck], landing_points=[[0.0, 3.0]])
        self.assertEqual(r["n_landing_ends"], 1)
        self.assertLessEqual(r["landing_max_abs_step_mm"], 5)

    def test_samples_on_elevated_stations_are_reported_not_counted(self):
        """M2-b: a 1 m sample whose nearest classified station is an elevated end is a run-end sample: excluded from
        the landing population but reported with its step; without elevated_points nothing changes (M2-a)."""
        from compiler.real.continuity import bridge_end_steps
        road = _feat("road", "road", -10.0, 0.0, 1.0, 1.0, 0)
        deck = _feat("deck", "road", 0.0, 20.0, 1.3, 2.3, 1)          # 0.3 m step everywhere
        lp, ep = [[0.0, 2.45]], [[0.0, 2.95]]      # sample y=3: 0.55 m from the landing, 0.05 m from the elevated end
        r0 = bridge_end_steps([road, deck], landing_points=lp)
        self.assertGreater(r0["landing_max_abs_step_mm"], TOL_MM)
        r1 = bridge_end_steps([road, deck], landing_points=lp, elevated_points=ep)
        e = [x for x in r1["ends"] if x.get("landing")][0]
        self.assertGreater(e["landing_run_end_samples"], 0)
        self.assertGreater(r1["landing_run_end_max_abs_step_mm"], TOL_MM)
        self.assertGreater(e["landing_pts_max_abs_step_mm"], TOL_MM)     # the sample AT the landing still fails

    def test_crossing_road_is_not_an_end(self):
        """A road that continues underneath the deck is a crossing, never a bridge end."""
        from compiler.real.continuity import bridge_end_steps
        road = _feat("road", "road", -10.0, 10.0, 0.0, 0.0, 0)
        deck = _feat("deck", "road", 0.0, 20.0, 6.0, 6.0, 1)
        self.assertEqual(bridge_end_steps([road, deck])["n_ends"], 0)


class TestRunCorrection(unittest.TestCase):
    def test_exact_at_every_station_fail_first(self):
        """The landing correction is exact at every outline station and linear between them (M2-b). Fail-first: the
        M2-a inverse-distance blend of the same stations misses mid-points by > T when dz varies fast along the end."""
        from compiler.real.scene import landing_runs, run_correction
        x = np.arange(0.0, 10.01, 0.5)
        gp = np.column_stack([x, np.zeros_like(x)])
        dz = np.where(x < 5, 0.0, -1.0) + 0.05 * x                 # a 1 m jump in dz along the end (cf. 92769, 436287)
        runs = landing_runs(np.arange(len(x)), np.zeros(len(x), np.int64), gp, dz)
        self.assertEqual(len(runs), 1)
        self.assertLess(np.abs(run_correction(runs, 20.0, gp[:, 0], gp[:, 1]) - dz).max(), 1e-9)
        mid = (gp[:-1] + gp[1:]) / 2
        lin = (dz[:-1] + dz[1:]) / 2
        self.assertLess(np.abs(run_correction(runs, 20.0, mid[:, 0], mid[:, 1]) - lin).max(), 1e-9)
        d2 = (mid[:, None, 0] - gp[None, ::4, 0]) ** 2 + (mid[:, None, 1] - gp[None, ::4, 1]) ** 2   # M2-a: 2 m samples
        w = 1.0 / (d2 + 0.01)
        idw = (w * dz[None, ::4]).sum(axis=1) / w.sum(axis=1)
        self.assertGreater(np.abs(idw - lin).max() * 1000, TOL_MM)

    def test_split_runs_and_ring_closure(self):
        from compiler.real.scene import landing_runs
        gp = np.array([[0, 0], [1, 0], [5, 0], [6, 0], [9, 0]], float)
        ring = np.zeros(10, np.int64)
        runs = landing_runs(np.array([0, 1, 5, 6, 9]), ring, gp, np.zeros(5))
        self.assertEqual(len(runs), 2)                    # 9 -> 0 wraps the ring: [9, 0, 1] and [5, 6]
        self.assertEqual(len(runs[0][1]), 3)


class TestDeckFitInput(unittest.TestCase):
    def _sidecar(self, tmp, payload: bytes, licence="CC0-1.0 AND CC-BY-4.0"):
        import hashlib
        p = Path(tmp) / "derived" / "deck_fits.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(payload)
        h = hashlib.sha256(payload).hexdigest()
        (p.parent / "deck_fits.json.provenance.json").write_text(json.dumps(
            {"licence_id": licence, "attribution": "AHN; GeoTiles; BGT; NWB", "sha256": h}))
        return h

    def test_missing_pin_hard_fails(self):
        from compiler.real.sources import open_input
        with tempfile.TemporaryDirectory() as tmp:
            h = self._sidecar(tmp, b'{"schema": "o3e.deck_height_observations"}')
            spec = {"path": "derived/deck_fits.json", "source_id": "nl.ahn4.deckfit", "kind": "deck_obs"}
            with self.assertRaisesRegex(AdapterError, "requires a sha256 pinned"):
                open_input("deck_fits", spec, tmp)
            with self.assertRaisesRegex(AdapterError, "region pin"):
                open_input("deck_fits", dict(spec, sha256="0" * 64), tmp)
            inp = open_input("deck_fits", dict(spec, sha256=h), tmp)        # positive control
            self.assertEqual(inp.digest, "sha256:" + h)

    def test_stale_fit_fails_loudly(self):
        from compiler.real.scene import load_deck_fits
        from compiler.real.sources import open_input

        class Inp:
            def __init__(self, d):
                self.digest = d
        doc = {"schema": "o3e.deck_height_observations", "schema_version": 1, "vertical_datum": "NAP (AHN4)",
               "inputs": {"bgt_nwb": {"bgt_wegdeel": {"sha256": "sha256:aa"}}}, "decks": []}
        with tempfile.TemporaryDirectory() as tmp:
            h = self._sidecar(tmp, json.dumps(doc).encode())
            inp = open_input("deck_fits", {"path": "derived/deck_fits.json", "source_id": "nl.ahn4.deckfit",
                                           "kind": "deck_obs", "sha256": h}, tmp)
            self.assertEqual(load_deck_fits(inp, {"bgt_wegdeel": Inp("sha256:aa")}), [])
            with self.assertRaisesRegex(AdapterError, "STALE"):
                load_deck_fits(inp, {"bgt_wegdeel": Inp("sha256:bb")})
            with self.assertRaisesRegex(AdapterError, "STALE"):
                load_deck_fits(inp, {})

    def test_region_pins_the_real_sidecar(self):
        region = json.loads(REGION.read_bytes())
        spec = region["inputs"]["deck_fits"]
        self.assertEqual(spec["kind"], "deck_obs")
        self.assertRegex(spec["sha256"], "^[0-9a-f]{64}$")


class TestWidthAssertion(unittest.TestCase):
    def _obs(self, kind, asr):
        from compiler.observations import Provenance
        prov = Provenance("syn-x", "v", "v", "v", "CC0-1.0", "a", ("synthetic@1",), ("o3e.synthetic-fixture@1",))
        return Observation(external_key="k", feature_class="road", kind=kind, frame_digest="f",
                           positions_q=np.zeros((3, 3), np.int64), triangles=np.array([[0, 1, 2]], np.int64),
                           provenance=prov, attributes=(), assertions=asr)

    def test_width_is_all_or_nothing_and_meet(self):
        full = (("footprint", Kind.OBSERVED), ("height", Kind.OBSERVED), ("surface", Kind.OBSERVED))
        self.assertEqual(len(self._obs(Kind.OBSERVED, full).assertions), 3)
        ext = full + (("width", Kind.INFERRED),)
        self.assertEqual(self._obs(Kind.INFERRED, ext).kind, Kind.INFERRED)
        with self.assertRaises(ProvenanceError):            # width INFERRED cannot be up-labelled by the others
            self._obs(Kind.OBSERVED, ext)
        with self.assertRaises(ProvenanceError):            # partial vector: height + width only
            self._obs(Kind.INFERRED, (("height", Kind.OBSERVED), ("width", Kind.INFERRED)))
        with self.assertRaises(ProvenanceError):            # unknown extension name
            self._obs(Kind.INFERRED, full + (("colour", Kind.INFERRED),))


@unittest.skipUnless(HAVE_DATA, "Rotterdam data or PC-1 sidecar absent")
class TestRotterdamScene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.real import pipeline_real
        from compiler.real.pointcloud import load_observations
        from compiler.real.scene import SceneBuilder
        region = pipeline_real.load_region(REGION)
        cls.b = SceneBuilder(region, DATA_ROOT)
        cls.feats, cls.rels, cls.rep = cls.b.run()
        cls.fits = {f.group_id: f for f in load_observations(FITS)}

    def test_observed_deck_heights_equal_fit(self):
        """Every deck vertex whose height is labelled observed equals the PC-1 fit within quantisation (1 mm), and
        a feature's height assertion is OBSERVED only if every vertex is unedited (meet)."""
        n_obs = 0
        for f in self.feats:
            g = f.attrs.get("deck_fit_group")
            if not g:
                continue
            c = self.b.comps[[i for i, c in enumerate(self.b.comps) if c["fit"] is not None
                              and c["fit"].group_id == g][0]]
            top = f.verts if f.cls != "bridge_structure" else f.verts[np.isin(np.arange(len(f.verts)),
                                                                                f.tris.ravel())]
            zi = c["zinfo"](top[:, 0], top[:, 1])
            z_fit, code = self.fits[g].z_at(top[:, 0], top[:, 1], apply_ramps=False)
            unedited = np.isin(zi["code"], (1, 4)) & (zi["w_rule"] == 0) & (np.abs(zi["corr"]) < 5e-4) & \
                (np.abs(zi["z"] - zi["z_pre"]) < 5e-4)
            on_top = np.abs(top[:, 2] - zi["z"]) < 1e-6
            m = unedited & on_top
            n_obs += int(m.sum())
            if m.any():
                self.assertLessEqual(float(np.abs(top[m, 2] - z_fit[m]).max()), 0.001, f.key)
            h = dict(f.assertions)["height"]
            if h == Kind.OBSERVED:
                self.assertEqual(f.attrs["deck_z_observed_permille"], 1000, f.key)
        self.assertGreater(n_obs, 1000)

    def test_erasmusbrug_crest(self):
        crest = max(f.verts[:, 2].max() for f in self.feats if f.attrs.get("deck_fit_group", "").startswith(
            "deckgrp-710e"))
        self.assertAlmostEqual(crest, 16.63, delta=0.15)       # PC-1 LOCAL-MEASURED 16.6 +/- 0.15 m NAP

    def test_all_fitted_groups_matched(self):
        st = self.rep["deck_fits"]
        self.assertEqual(st["component_mismatch"], 0)
        self.assertEqual(len(st["matched"]), sum(f.status == "fitted" for f in self.fits.values()))

    def test_landing_steps_vanish(self):
        """At every scene-detected ground landing the deck meets the road: step <= T at landing points (M2-b: was an
        expected failure, 5 ends 129-2744 mm). Samples whose nearest classified station is an elevated end are not
        landing samples; they must be REPORTED (landing_run_end_*), not dropped."""
        from compiler.real.continuity import bridge_end_steps
        r = bridge_end_steps(self.feats, region_bbox=self.b.bbox,
                             landing_points=np.asarray(self.rep["landing_points_mm"]) / 1000.0,
                             elevated_points=np.asarray(self.rep["elevated_end_points_mm"]) / 1000.0)
        self.assertGreaterEqual(r["n_landing_ends"], 19)
        bad = [e for e in r["ends"] if e.get("landing") and (e.get("landing_pts_max_abs_step_mm") or 0) > TOL_MM]
        self.assertEqual(bad, [], bad)
        for e in r["ends"]:
            if e.get("landing"):
                self.assertIn("landing_run_end_samples", e)
        self.assertIn("landing_run_end_max_abs_step_mm", r)

    def test_level1_bgt_piers_are_piers(self):
        """BGT overbruggingsdeel type pijler at relatieveHoogteligging >= 1 is a pier, never a deck plate (M2-a: five
        2 m^2 plates floating at the 7.32 m rule plateau)."""
        keys = set(self.rep["piers_from_level_ge1"])
        self.assertEqual(len(keys), 5)
        deck_keys = {f.key for f in self.feats if f.cls in ("deck_surface", "bridge_structure", "road", "structure")
                     and int(f.attrs.get("bgt_level", 0)) >= 1}
        self.assertFalse(keys & deck_keys)
        piers = {f.key for f in self.feats if f.cls == "bridge_pier"}
        self.assertGreaterEqual(len(keys & piers), 4)          # one may lack headroom (pier_no_headroom, counted)

    def test_at_grade_keeps_surfaces_the_deck_clears(self):
        """Item 3 (M2-b): no water face is dropped under an at-grade zone unless the deck is within gap of the water
        level there; M2-a dropped 474 m^2 of water 6 m below the dcd5 landing deck."""
        st = self.rep["at_grade_level0"]
        water = [p for p in st.get("pieces", []) if p[0] == "bgt_waterdeel"]
        self.assertLess(sum(p[2] for p in water) / 1e6, 10.0, water)
        self.assertGreater(st["faces_kept_clear_below_deck"], 0)

    def test_no_rule_deck_pushes_an_observed_deck(self):
        """Item 4: report.deck_stack_push lists every deck vertex raised by a lower deck; an observed deck raised by a
        rule-height deck (evidence inversion) must not occur."""
        self.assertIn("deck_stack_push", self.rep)
        self.assertFalse([p for p in self.rep["deck_stack_push"] if p["evidence_inversion"]])

    def test_clipped_decks_marked(self):
        """clipped_by_region is a COMPONENT property: set on every piece of a deck component whose outline runs along
        the region boundary (no landing is inferred there), and only on those."""
        import shapely
        ring = shapely.boundary(shapely.box(*self.b.bbox)).buffer(1e-3)
        flagged = [c for c in self.b.comps if c["clipped_by_region"]]
        self.assertTrue(flagged)
        for c in self.b.comps:
            self.assertEqual(bool(c["clipped_by_region"]), bool(shapely.intersects(shapely.boundary(c["geom"]), ring)))
        for f in self.feats:
            if "clipped_by_region" in f.attrs and f.cls != "bridge_abutment":
                self.assertIn(f.attrs["clipped_by_region"], (0, 1))


BERGEN = REPO / "compiler" / "real" / "regions" / "bergen_slice1.json"
HAVE_BERGEN = (DATA_ROOT / "raw" / "nvdb" / "bergen_slice1" / "vegobjekter_60_bru.json").exists()


@unittest.skipUnless(HAVE_BERGEN, "Bergen data absent")
class TestBergenDecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.real import pipeline_real
        from compiler.real.scene_no import NorwaySceneBuilder
        cls.b = NorwaySceneBuilder(pipeline_real.load_region(BERGEN), DATA_ROOT)
        cls.feats, cls.rels, cls.rep = cls.b.run()

    def test_nygard_lid_records_are_not_decks(self):
        """NVDB 'Nygard fra/mot sentrum' carry the road Z UNDER an 11-12 m structure (PC-1 DOM check): never decks."""
        names = {f.attrs.get("nvdb_name", "") for f in self.feats if f.cls == "bridge_structure"}
        self.assertFalse({n for n in names if n.startswith("Nyg\u00e5rd fra") or n.startswith("Nyg\u00e5rd mot")})
        skipped = {r[1] for r in self.rep["structures"]["bridges_not_emitted"]}
        self.assertTrue({"Nyg\u00e5rd fra sentrum", "Nyg\u00e5rd mot sentrum"} <= skipped)

    def test_deck_property_provenance(self):
        for f in self.feats:
            if f.cls != "bridge_structure":
                continue
            a = dict(f.assertions)
            self.assertEqual(set(a), {"footprint", "height", "surface", "width"}, f.key)
            # M2-b: OBSERVED only if no top vertex was moved by the landing blend or the clamp (meet over vertices)
            self.assertEqual(a["height"], Kind.OBSERVED if f.attrs["deck_z_edit_max_mm"] == 0 else Kind.INFERRED, f.key)
            if f.attrs["deck_at_grade_cells"]:
                self.assertEqual(a["height"], Kind.INFERRED, f.key)
            self.assertEqual(a["width"], Kind.OBSERVED if f.attrs["width_rule"] == "nvdb_bredde" else Kind.INFERRED)
            self.assertEqual(f.kind, Kind.INFERRED)            # meet: surface (slab) and footprint (buffer) INFERRED

    def test_linked_roads_reach_the_deck(self):
        """Approach roads are cut back by the deck joint only (no 1 m gap): every end with a road has gap <= 1 mm,
        unless the road was removed for another reason (reported as gap > 0)."""
        from compiler.real.continuity import centreline_end_steps
        r = centreline_end_steps(self.feats, [(d["rec"].key, d["zf_obs"].line, d["geom"]) for d in self.b.comps])
        self.assertGreater(r["n_with_road"], 0)
        zero_gap = [e for e in r["ends"] if e.get("gap_mm") == 0]
        self.assertGreater(len(zero_gap), r["n_with_road"] // 2)

    def test_landing_ends_meet_the_road(self):
        """M2-b port: at every Bergen end the scene classifies as a landing (all cap stations within the PC-1 1 m
        rule), the deck meets the road along the centreline: |step| <= T. Elevated ends are reported per end."""
        from compiler.real.continuity import centreline_end_steps
        land = []
        for d in self.rep["deck_ends"]:
            for e in d["ends"]:
                self.assertIn(e["status"], ("landing", "partial_landing", "elevated_end", "no_road", "no_cap",
                                            "tunnel_portal_structure",
                                            "outside_or_region_edge"))
                if e["status"] == "landing":
                    land.append((d["key"], np.asarray(e["end"]) / 1000.0))
        self.assertGreaterEqual(len(land), 3)
        # measured ACROSS the whole end cap (not only where the centreline crosses: the II Hoyre cap has no centreline
        # crossing after the overlap trim): deck top just inside vs approach road just outside the 5 mm joint + cut
        from compiler.real.continuity import TopSurface
        deck_top = TopSurface([f for f in self.feats if not f.lines and f.cls == "bridge_structure"])
        road_top = TopSurface([f for f in self.feats if not f.lines and f.cls == "road"])
        comps = {d["rec"].key: d for d in self.b.comps}
        checked = 0
        for key, E in land:
            d = comps[key]
            xyz = d["zf_obs"].xyz[:, :2]
            k = 0 if np.hypot(*(xyz[0] - E)) < np.hypot(*(xyz[-1] - E)) else -1
            T = (xyz[1] - xyz[0]) if k == 0 else (xyz[-2] - xyz[-1])
            T = T / np.hypot(*T)
            N = np.array([-T[1], T[0]])
            off = np.linspace(-(d["w"] / 2 - 0.3), d["w"] / 2 - 0.3, 9)
            P = E[None, :] + off[:, None] * N[None, :]
            zd = deck_top.z_at(P[:, 0] + 0.05 * T[0], P[:, 1] + 0.05 * T[1])
            zr = road_top.z_at(P[:, 0] - 0.06 * T[0], P[:, 1] - 0.06 * T[1])
            ok = np.isfinite(zd) & np.isfinite(zr)
            if not ok.any():
                continue
            checked += 1
            self.assertLessEqual(float(np.abs(zd - zr)[ok].max()) * 1000, TOL_MM, (key, (zd - zr)[ok]))
        self.assertGreaterEqual(checked, 3)

    def test_supports_respect_declared_span(self):
        """Supports from NVDB 'Lengste spenn': spacing <= declared span, never at-grade, never on a road/building."""
        placed = [p for p in self.rep["piers"] if p["status"] == "placed"]
        self.assertTrue(placed)
        decl = {f.key: f.attrs.get("nvdb_lengste_spenn_mm") for f in self.feats if f.cls == "bridge_structure"}
        for p in placed:
            self.assertLessEqual(p["spacing_mm"], decl[p["bridge"]])
        piers = [f for f in self.feats if f.cls == "bridge_pier"]
        self.assertEqual(len(piers), len(placed) - self.rep["dropped"].get("pier_no_headroom", 0))
        for f in piers:
            self.assertEqual(f.kind, Kind.INFERRED)
            self.assertEqual(f.attrs["support_rule"], "nvdb_lengste_spenn_min_supports_equal_spacing")


if __name__ == "__main__":
    unittest.main()
