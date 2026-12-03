"""BIN-1: binary product contracts (features.arrow o3e.features v2, collision.o3col v2) and delivery packaging.

Invariants under test: (1) the authority round-trips bit-exactly (canonical feature record bytes, int64 quanta);
(2) encoding is byte-deterministic (in process and across processes); (3) truncated/corrupt/unknown-version bytes are
refused (never decoded to something else); (4) collision v2 decodes to exactly the authority's ENU doubles;
(5) delivery compression is a verified transform of the authority, never a source of truth."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon, delivery, product_formats as pf
from compiler.coordinates import frame_from_geodetic

TMP = os.environ.get("O3E_TEST_TMP")
REPO = Path(__file__).resolve().parents[2]
LEGACY_BERGEN = Path("/home/tecnagamer/open3dearth-data/out/val2/bergen/build/releases/"
                     "c2cadbe87cef4edbf42350a52804ce514fe2fc08882654e4618fb733d3c1fe69")


def make_records(frame, extreme=True):
    o = np.array(frame.origin_q, dtype=np.int64)
    lim = 2 ** 31 - 1
    pts = np.array([[0, 0, 0], [1000, 0, 5], [0, 1000, -5], [lim, -lim, 7], [-lim, lim, -lim]], np.int64)
    if not extreme:
        pts = pts[:3]
    recs = []
    for i, (cls, tris) in enumerate((("road", [0, 1, 2] + ([1, 3, 4] if extreme else [])), ("road_centerline", []),
                                     ("building", [2, 1, 0]))):
        recs.append({"schema": "o3e.feature", "schema_version": 1, "feature_id": f"f-t-{i:03d}", "class": cls,
                     "kind": "INFERRED" if i else "OBSERVED", "frame": frame.digest,
                     "observations": [f"obs-{i:064x}"], "external_keys": [["src.a", f"k{i}"], ["src.b", "ü-ß"]],
                     "attributes": [["a_int", -7 * i], ["b_str", "x\"y"], ["c_bool", True], ["d_none", None],
                                    ["e_big", 2 ** 62]],
                     "assertions": [["footprint", "OBSERVED"], ["height", "INFERRED"]],
                     "positions_q": [int(v) for v in (pts + o).ravel()], "triangles": tris})
    return [canon.canonical_bytes(r) for r in recs]


class FeaturesArrow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = frame_from_geodetic(60.39, 5.32, 10.0)
        cls.blobs = make_records(cls.frame)
        cls.data = pf.features_arrow(cls.blobs, cls.frame.to_record())

    def test_roundtrip_is_bit_exact(self):
        dec = pf.read_features_arrow(self.data)
        self.assertEqual([pf.feature_record_bytes(f) for f in dec["features"]],
                         sorted(self.blobs, key=lambda b: json.loads(b)["feature_id"]))
        self.assertEqual(dec["frame_record"], self.frame.to_record())
        self.assertEqual(dec["features"][0]["positions_q"].dtype, np.int64)

    def test_input_order_does_not_matter_and_bytes_are_deterministic(self):
        self.assertEqual(pf.features_arrow(list(reversed(self.blobs)), self.frame.to_record()), self.data)

    def test_bytes_identical_in_a_fresh_process(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import hashlib; "
                "from compiler.tests.test_product_formats import make_records; "
                "from compiler.coordinates import frame_from_geodetic; from compiler import product_formats as pf; "
                "f = frame_from_geodetic(60.39, 5.32, 10.0); "
                "print(hashlib.sha256(pf.features_arrow(make_records(f), f.to_record())).hexdigest())")
        out = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(REPO)], capture_output=True, text=True,
                             check=True).stdout.strip()
        self.assertEqual(out, canon.hex_of(canon.digest_bytes(self.data)))

    def test_offset_outside_int32_is_refused(self):
        r = json.loads(self.blobs[0])
        r["positions_q"][9] += 1                       # x of vertex 3: origin + 2^31 exactly
        with self.assertRaises(pf.ProductFormatError):
            pf.features_arrow([canon.canonical_bytes(r)], self.frame.to_record())

    def test_wrong_frame_or_record_version_refused(self):
        other = frame_from_geodetic(51.9, 4.48, 0.0)
        with self.assertRaises(pf.ProductFormatError):
            pf.features_arrow(self.blobs, other.to_record())
        r = json.loads(self.blobs[0])
        r["schema_version"] = 2
        with self.assertRaises(pf.ProductFormatError):
            pf.features_arrow([canon.canonical_bytes(r)], self.frame.to_record())

    def test_truncated_or_garbage_refused(self):
        for n in (0, 5, 12, len(self.data) // 3, len(self.data) // 2, len(self.data) - 7, len(self.data) - 1):
            with self.assertRaises(pf.ProductFormatError, msg=f"prefix {n}"):
                pf.read_features_arrow(self.data[:n])
        with self.assertRaises(pf.ProductFormatError):
            pf.read_features_arrow(b"ARROW1" + b"\x00" * 64 + b"ARROW1")

    def test_unknown_product_version_refused(self):
        import pyarrow as pa
        t = pa.ipc.open_file(pa.py_buffer(self.data)).read_all()
        for k, v in ((b"o3e.schema_version", b"3"), (b"o3e.schema", b"o3e.other"),
                     (b"o3e.record_schema", b"o3e.feature/2")):
            md = dict(t.schema.metadata)
            md[k] = v
            sink = pa.BufferOutputStream()
            with pa.ipc.new_file(sink, t.schema.with_metadata(md)) as w:
                w.write_table(t.replace_schema_metadata(md))
            with self.assertRaises(pf.ProductFormatError, msg=k):
                pf.read_features_arrow(sink.getvalue().to_pybytes())

    def test_legacy_json_reader_hard_fails_on_unknown_version(self):
        doc = {"schema": "o3e.feature", "schema_version": 1, "collection": True, "features": []}
        self.assertEqual(pf.read_features_json(canon.canonical_bytes(doc))["features"], [])
        doc["schema_version"] = 2
        with self.assertRaises(pf.ProductFormatError):
            pf.read_features_json(canon.canonical_bytes(doc))

    @unittest.skipUnless((LEGACY_BERGEN / "features.json").is_file(), "legacy Bergen baseline not present")
    def test_real_legacy_baseline_migrates_bit_exactly(self):
        dec = pf.read_features_json((LEGACY_BERGEN / "features.json").read_bytes())
        blobs = [pf.feature_record_bytes(f) for f in dec["features"]]
        man = json.loads((LEGACY_BERGEN / "manifest.json").read_bytes())
        data = pf.features_arrow(blobs, man["frame"]["record"])
        back = pf.read_features_arrow(data)["features"]
        self.assertEqual([pf.feature_record_bytes(f) for f in back], blobs)


class CollisionV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = frame_from_geodetic(60.39, 5.32, 10.0)
        V = np.array([[0, 0, 0], [10, 0, 0], [0, 10, 0], [10, 10, 1.5], [-3000.25, 2500.5, 40.0]])
        q = cls.frame.local_to_ecef_q(V)
        cls.feats = [{"feature_id": "f-b", "class": "road", "kind": "INFERRED", "positions_q": q[[1, 3, 2]],
                      "triangles": np.array([[0, 1, 2]])},
                     {"feature_id": "f-a", "class": "terrain", "kind": "INFERRED", "positions_q": q,
                      "triangles": np.array([[0, 1, 2], [1, 3, 2], [0, 4, 1]])},
                     {"feature_id": "f-c", "class": "road_centerline", "kind": "INFERRED", "positions_q": q[:2],
                      "triangles": np.zeros((0, 3), np.int64)}]
        cls.data = pf.collision_o3col_v2(cls.feats, cls.frame.to_record(), lambda f: {"class": f["class"]})

    def test_decodes_to_exactly_the_authority_doubles(self):
        col = pf.read_o3col(self.data)
        V = pf.collision_enu(col, self.frame)
        want = np.concatenate([self.frame.ecef_q_to_local(f["positions_q"])[f["triangles"]]
                               for f in sorted(self.feats, key=lambda f: f["feature_id"]) if len(f["triangles"])])
        self.assertTrue(np.array_equal(V[col["T"]], want))
        self.assertEqual(len(V), 5)                                         # welded across features
        self.assertEqual(col["S"].tolist(), [0, 0, 0, 1])
        self.assertEqual([s["feature_id"] for s in col["header"]["surfaces"]], ["f-a", "f-b"])   # lines excluded
        self.assertEqual(pf.collision_o3col_v2(list(reversed(self.feats)), self.frame.to_record(),
                                               lambda f: {"class": f["class"]}), self.data)

    def test_corrupt_truncated_or_unknown_version_refused(self):
        (hl,) = struct.unpack_from("<I", self.data, 8)
        o = 12 + hl
        bad_index = bytearray(self.data)
        struct.pack_into("<I", bad_index, o + 5 * 12, 99)                  # triangle index past n_vertices
        bad_range = bytearray(self.data)
        struct.pack_into("<I", bad_range, len(self.data) - 4, 3)           # last range != n_triangles
        hdr = json.loads(self.data[12:12 + hl])
        hdr["schema_version"] = 3
        h3 = canon.canonical_bytes(hdr)
        h3 += b" " * ((8 - (len(h3) + 12) % 8) % 8)
        v3 = self.data[:8] + struct.pack("<I", len(h3)) + h3 + self.data[o:]
        for name, b in (("trunc", self.data[:-1]), ("trail", self.data + b"\x00"), ("magic", b"O3ECOL\x00\x03" +
                        self.data[8:]), ("short", self.data[:10]), ("index", bytes(bad_index)),
                        ("range", bytes(bad_range)), ("version", v3)):
            with self.assertRaises(pf.ProductFormatError, msg=name):
                pf.read_o3col(b)

    def test_frame_mismatch_refused(self):
        with self.assertRaises(pf.ProductFormatError):
            pf.collision_enu(pf.read_o3col(self.data), frame_from_geodetic(51.9, 4.48, 0.0))


class Delivery(unittest.TestCase):
    def test_package_and_unpack_verify_against_the_authority(self):
        frame = frame_from_geodetic(60.39, 5.32, 10.0)
        with tempfile.TemporaryDirectory(dir=TMP) as td:
            rel = Path(td) / ("ab" * 32)
            rel.mkdir()
            files = {"features.arrow": pf.features_arrow(make_records(frame), frame.to_record()),
                     "provenance.json": b'{"x":1}'}
            for n, b in files.items():
                (rel / n).write_bytes(b)
            man = {"schema": "o3e.manifest", "products": {n: {"digest": canon.digest_bytes(b), "size": len(b)}
                                                          for n, b in files.items()}}
            (rel / "manifest.json").write_bytes(canon.canonical_bytes(man))
            out = Path(td) / "pkg"
            d1 = delivery.package(rel, out)
            self.assertEqual(delivery.package(rel, Path(td) / "pkg2"), d1)        # deterministic delivery
            back = Path(td) / "back"
            delivery.unpack(out, back)
            for n, b in files.items():
                self.assertEqual((back / n).read_bytes(), b)
            z = out / "features.arrow.zst"
            z.write_bytes(z.read_bytes()[:-3])                                     # damaged delivery file
            with self.assertRaises(delivery.DeliveryError):
                delivery.unpack(out, Path(td) / "back2")


if __name__ == "__main__":
    unittest.main()
