"""Opt-in CITY-2 held data proof. Run with python -I -B as documented in handoffs/CITY-2-stage2.md."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np
import rasterio
import shapely

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from compiler.real import sources, sources_no, shore_surface as ss
from tools import city_mosaic as m

ROOTS = None


def read(path):
    return json.loads(path.read_bytes())


def load(path, box):
    return sources_no.load_osm(SimpleNamespace(path=path, name="osm"), box, 6347)[0]


def piers(doc):
    return {p["key"]: p["cells"] for p in doc["piers"] if p.get("accepted")}


class CityProof(unittest.TestCase):
    @unittest.skipUnless(__name__ == "__main__", "requires local CITY-2 proof roots")
    def test_fells(self):
        data, small, square = ROOTS
        cfg = m.city.load_config()
        ref = read(m.TEMPLATE)
        got, parent = [read(p / cfg["region_json"]) for p in (small, square)]
        m.verify(got, small)
        m.verify(parent, square)
        for name in m.FILES:
            sources.open_input(name, ref["inputs"][name], data)
        box = tuple(v / 1000 for v in ref["bbox_mm"])
        self.assertEqual(got["bbox_mm"], ref["bbox_mm"])
        chunk = dict(name="fells", box_mm=ref["bbox_mm"])
        cut = m.chunks.osm_precrop(parent, [chunk], square, square / "check/precrop", cfg["osm_margin_m"])
        doc = m.chunks.load_osm_doc(cut["fells"])
        self.assertEqual(doc, read(small / got["inputs"]["osm"]["path"]))
        del doc
        # Same generator inputs before chunks.chunk_osm intentionally drops edge-crossing buildings.
        held = load(data / ref["inputs"]["osm"]["path"], box)
        observed = load(small / got["inputs"]["osm"]["path"], box)
        for cat in ("building", "water", "highway"):
            a, b = [{e.key: (e.tags, e.geom.wkb) for e in dataset[cat]} for dataset in (held, observed)]
            self.assertEqual(a.keys(), b.keys())
            self.assertTrue(all(a[k] == b[k] for k in a), cat)
            print(cat, len(a))
        a, b = [sources_no.sea_polygon_ways(dataset["coastline"], box) for dataset in (held, observed)]
        self.assertEqual(a[2], b[2])
        self.assertTrue(a[0].equals(b[0]))
        print("coastline", len(held["coastline"]), len(observed["coastline"]), "contributing", a[2])
        crop, products = m.chunks.chunk_region(parent, chunk, square, "check", m.chunks.load_osm_doc(cut["fells"]))
        self.assertEqual(len(products), 3)
        m.chunks.verify_crops(parent, chunk, crop, square)
        m.verify(crop, square)
        obs = read(data / ref["inputs"]["shore_obs"]["path"])
        # PIER-1 clips piers before fitting. Require independent PIER-1 bytes at both
        # measurement extents and account separately for every cross-extent change.
        reference = read(square / "reference.json")
        parent_obs = read(square / parent["inputs"]["shore_obs"]["path"])
        self.assertTrue(reference["piers"] == parent_obs["piers"])
        self.assertTrue(reference["band"]["cells"] == parent_obs["band"]["cells"])
        whole = {k: g for k, g, _, _ in ss.osm_piers(square / parent["inputs"]["osm"]["path"],
                                                     m.PROOFS["square"], 6347) if g is not None}
        for region, root in ((got, small), (crop, square)):
            for k in ("dtm", "lidar_surface"):
                with rasterio.open(data / ref["inputs"][k]["path"]) as a, rasterio.open(root / region["inputs"][k]["path"]) as b:
                    self.assertEqual((a.crs, a.transform, a.shape, a.dtypes, a.nodata),
                                     (b.crs, b.transform, b.shape, b.dtypes, b.nodata))
                    diff = np.count_nonzero(a.read(1).view("u4") != b.read(1).view("u4"))
                    print(region["name"], k, a.shape, "different", diff)
                    self.assertEqual(diff, 0)
            shore = read(root / region["inputs"]["shore_obs"]["path"])
            self.assertEqual(shore["grid"], obs["grid"])
            self.assertEqual(shore["water_level_mm"], obs["water_level_mm"])
            expected = piers(obs)
            actual = piers(shore)
            self.assertEqual(actual.keys(), expected.keys())
            if region is got:
                self.assertTrue(actual == expected)
                self.assertTrue(shore["band"]["cells"] == obs["band"]["cells"])
            else:
                dc = (ref["bbox_mm"][0] - parent["bbox_mm"][0]) // 1000
                dr = (parent["bbox_mm"][3] - ref["bbox_mm"][3]) // 1000

                def reindex(cells):
                    return [[i-dc, j-dr, z, n] for i, j, z, n in cells
                            if dc <= i < dc+obs["grid"]["cols"] and dr <= j < dr+obs["grid"]["rows"]]

                delta = []
                fitted = piers(reference)
                for key in expected:
                    self.assertTrue(actual[key] == reindex(fitted[key]))
                    self.assertEqual([v[:2] for v in actual[key]], [v[:2] for v in expected[key]])
                    if whole[key].within(shapely.box(*box)):
                        self.assertTrue(actual[key] == expected[key])
                    changed = [(a, b) for a, b in zip(actual[key], expected[key]) if a != b]
                    if changed:
                        self.assertFalse(whole[key].within(shapely.box(*box)))
                        print("crossing pier", key, "different", len(changed))
                        delta.extend(changed)
                band = shore["band"]["cells"]
                self.assertTrue(band == reindex(reference["band"]["cells"]))
                extras = set(map(tuple, band)) - set(map(tuple, obs["band"]["cells"]))
                self.assertTrue(set(map(tuple, obs["band"]["cells"])).issubset(set(map(tuple, band))))
                self.assertTrue(all(row >= obs["grid"]["rows"] - 4 for _, row, _, _ in extras))
                print("crop vs held, deck changes", len(delta), "flag changes", sum(a[3] != b[3] for a, b in delta),
                      "max mm", max((abs(a[2]-b[2]) for a, b in delta), default=0), "extra band", len(extras))
            print(region["name"], len(actual), "piers", sum(map(len, actual.values())), "deck", len(shore["band"]["cells"]), "band")
            osm_path = root / region["inputs"]["osm"]["path"]
            have = {k for k, geom, _, _ in ss.osm_piers(osm_path, box, 6347) if geom is not None}
            self.assertTrue(set(actual) <= have)
        print("post chunk_osm buildings", len(load(square / crop["inputs"]["osm"]["path"], box)["building"]))


if __name__ == "__main__":
    ROOTS = tuple(map(Path, sys.argv[1:]))
    unittest.main(argv=sys.argv[:1])
