"""REV-2 (M3-R-01/M3-R-02): the manifest's product set + bound ledger is the ONE integrity authority for
`compiler validate` and delivery pack/unpack. Missing / corrupt / unbound / extra files fail closed through the
public entry points, for every declared product kind; delivery unpack never writes a recovered file on failure."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from compiler import canon, delivery
from compiler.build import OPTIONAL_RELEASE_FILES, RELEASE_FILES
from compiler.release_integrity import ReleaseIntegrityError, check_release
from compiler.validate.artifacts import IntegrityError, artifact_digests
from compiler.validate.run import validate_release

TMP = os.environ.get("O3E_TEST_TMP")
REAL = Path("/home/tecnagamer/open3dearth-data/out/m3v2/rotterdam/build/releases/"
            "13d317f6e5198d5a05065c11a51f3ebce5f83db525407f2b61a44186f87654a6")
KINDS = tuple(RELEASE_FILES + OPTIONAL_RELEASE_FILES) + ("ledger.json",)


def make_release(root: Path, names=KINDS[:-1]) -> Path:
    rel = root / "rel"
    rel.mkdir()
    files = {n: (f"content-of-{n}-" * 7).encode() for n in names}
    files["ledger.json"] = b'{"schema":"o3e.identity_ledger"}'
    for n, b in files.items():
        (rel / n).write_bytes(b)
    ent = lambda b: {"digest": canon.digest_bytes(b), "size": len(b)}
    man = {"schema": "o3e.manifest", "products": {n: ent(b) for n, b in files.items() if n != "ledger.json"},
           "identity": {"ledger": ent(files["ledger.json"])}}
    (rel / "manifest.json").write_bytes(canon.canonical_bytes(man))
    return rel


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(dir=TMP)
        self.root = Path(self.td.name)
        self.rel = make_release(self.root)

    def tearDown(self):
        self.td.cleanup()

    def mutations(self):
        """yield (label, release_dir) for every defect kind x every declared file kind."""
        for n in KINDS:
            for how in ("missing", "corrupt", "truncated", "directory"):
                d = self.root / f"m-{how}-{n}"
                shutil.copytree(self.rel, d)
                p = d / n
                if how == "missing":
                    p.unlink()
                elif how == "corrupt":
                    b = bytearray(p.read_bytes()); b[3] ^= 1; p.write_bytes(bytes(b))
                elif how == "truncated":
                    p.write_bytes(p.read_bytes()[:-1])
                else:
                    p.unlink(); p.mkdir()
                yield f"{how}:{n}", d
        for extra in ("stray.bin", "ownership.json.bak"):
            d = self.root / f"x-{extra}"
            shutil.copytree(self.rel, d)
            (d / extra).write_bytes(b"x")
            yield f"extra:{extra}", d
        d = self.root / "x-dir"
        shutil.copytree(self.rel, d)
        (d / "sub").mkdir()
        yield "extra:dir", d
        d = self.root / "x-unbound-product"          # file present, manifest does not declare it (and it is not extra-free)
        shutil.copytree(self.rel, d)
        m = json.loads((d / "manifest.json").read_bytes())
        del m["products"]["materials.json"]
        (d / "manifest.json").write_bytes(canon.canonical_bytes(m))
        yield "unbound:materials.json", d
        d = self.root / "x-no-ledger-binding"
        shutil.copytree(self.rel, d)
        m = json.loads((d / "manifest.json").read_bytes())
        del m["identity"]["ledger"]
        (d / "manifest.json").write_bytes(canon.canonical_bytes(m))
        yield "unbound:ledger.json", d


class Validate(Base):
    def test_positive_control_synthetic(self):
        for names in (RELEASE_FILES, RELEASE_FILES + OPTIONAL_RELEASE_FILES):
            sub = self.root / f"p{len(names)}"
            sub.mkdir()
            rel = make_release(sub, names)
            d = artifact_digests(rel)
            self.assertEqual(set(d), set(names) | {"ledger.json", "manifest.json"})

    def test_every_defect_fails_artifact_digests_and_validate(self):
        n = 0
        for label, d in self.mutations():
            with self.subTest(label):
                with self.assertRaises(IntegrityError):
                    artifact_digests(d)
                with self.assertRaises(ReleaseIntegrityError):
                    check_release(d)
                cache = self.root / f"cache-{n}"
                rep = validate_release(d, ["geometry"], cache_dir=cache)
                n += 1
                self.assertEqual(rep["integrity"]["status"], "FAIL")
                self.assertEqual(rep["status"], "FAIL")
                self.assertEqual(rep["checks"], [])
                self.assertEqual(rep["overall_state"], "FAIL")
                self.assertFalse(cache.exists() and any(cache.iterdir()))     # no verdict cached
        self.assertGreater(n, 40)

    def test_unadmissible_product_set_with_ledger(self):
        sub = self.root / "sub"
        sub.mkdir()
        d = make_release(sub, ("features.arrow", "provenance.json"))
        with self.assertRaises(IntegrityError):
            artifact_digests(d)

    def test_malformed_manifest(self):
        for bad in (b"not json", b"[]", b'{"products": {}}', b'{"products": {"a": 1}}'):
            (self.rel / "manifest.json").write_bytes(bad)
            with self.assertRaises(IntegrityError):
                artifact_digests(self.rel)


class Delivery(Base):
    def test_roundtrip_all_kinds(self):
        out = self.root / "pkg"
        delivery.package(self.rel, out)
        back = self.root / "back"
        delivery.unpack(out, back)
        self.assertEqual(sorted(p.name for p in back.iterdir()), sorted(p.name for p in self.rel.iterdir()))
        for p in self.rel.iterdir():
            self.assertEqual((back / p.name).read_bytes(), p.read_bytes())

    def test_pack_refuses_every_defect_and_writes_nothing(self):
        for label, d in self.mutations():
            with self.subTest(label):
                out = self.root / ("o-" + label.replace(":", "_"))
                with self.assertRaises(delivery.DeliveryError):
                    delivery.package(d, out)
                self.assertFalse(out.exists())

    def test_unpack_requires_exact_coverage(self):
        out = self.root / "pkg"
        delivery.package(self.rel, out)
        dj = json.loads((out / "delivery.json").read_bytes())
        # zero entries with matching manifest (the M3-R-02 reproduction)
        cases = {"zero_entries": lambda d: d.update(files={})}
        for n in KINDS:
            cases[f"omit:{n}"] = (lambda n: lambda d: d["files"].pop(n))(n)
        cases["unbound_entry"] = lambda d: d["files"].update(
            {"evil.bin": dict(d["files"]["provenance.json"], delivery_file="evil.bin.zst")})
        for label, mut in cases.items():
            with self.subTest(label):
                pkg = self.root / ("pkg-" + label.replace(":", "_"))
                shutil.copytree(out, pkg)
                doc = json.loads((pkg / "delivery.json").read_bytes())
                mut(doc)
                (pkg / "delivery.json").write_bytes(canon.canonical_bytes(doc))
                back = self.root / ("back-" + label.replace(":", "_"))
                with self.assertRaises(delivery.DeliveryError):
                    delivery.unpack(pkg, back)
                self.assertFalse(back.exists() and any(back.iterdir()))

    def test_unpack_damage_writes_no_partial_recovery(self):
        out = self.root / "pkg"
        delivery.package(self.rel, out)
        for n in KINDS:
            for how in ("missing", "corrupt", "extra"):
                with self.subTest(f"{how}:{n}"):
                    pkg = self.root / f"pkg-{how}-{n}"
                    shutil.copytree(out, pkg)
                    z = pkg / f"{n}.zst"
                    if how == "missing":
                        z.unlink()
                    elif how == "corrupt":
                        z.write_bytes(z.read_bytes()[:-2])
                    else:
                        (pkg / "extra.zst").write_bytes(b"x")
                    back = self.root / f"back-{how}-{n}"
                    with self.assertRaises(delivery.DeliveryError):
                        delivery.unpack(pkg, back)
                    self.assertFalse(back.exists() and any(back.iterdir()))        # all-or-nothing

    def test_unpack_manifest_substitution(self):
        out = self.root / "pkg"
        delivery.package(self.rel, out)
        m = json.loads((out / "manifest.json").read_bytes())
        m["products"].pop("assets.glb")
        (out / "manifest.json").write_bytes(canon.canonical_bytes(m))
        with self.assertRaises(delivery.DeliveryError):
            delivery.unpack(out, self.root / "back")


class KerbEvidence(unittest.TestCase):
    """M3-R-04: the assigned kerb height is INFERRED whatever the group evidence; observed support is separate."""

    def _emit(self, st):
        from unittest import mock
        from compiler.real import kerbs
        from compiler.observations import Kind
        added = []

        class P:
            inp, rec = "inp", mock.Mock(key="k")

        class K:
            stats = {}
            def walls(self):
                return [(P, None, None, st)]

        sb = mock.Mock(_kerbs=K(), report={})
        sb._add.side_effect = lambda *a, **kw: added.append((a, kw))
        with mock.patch("compiler.real.scene.combine_prov", lambda *a: None):
            kerbs.emit(sb, None)
        (a, kw), = added
        return a, kw, Kind

    def test_height_inferred_even_when_group_has_observed_steps(self):
        base = {"kerb_length_mm": 1000, "kerb_observed_length_mm": 300, "kerb_inferred_length_mm": 700,
                "kerb_h_p50_mm": 51, "kerb_h_max_mm": 51, "kerb_observed_support_permille": 300,
                "kerb_group_has_observed_steps": 1, "kerb_height_floored": 1}
        a, kw, Kind = self._emit(base)
        asr = dict(kw["assertions"])
        self.assertIs(asr["height"], Kind.INFERRED)
        self.assertEqual(a[6]["kerb_observed_support_permille"], 300)
        self.assertEqual(a[6]["kerb_height_floored"], 1)
        self.assertNotIn("kerb_height_observed", a[6])


@unittest.skipUnless(REAL.is_dir(), "saved Rotterdam M3-V2 release not present")
class RealRelease(unittest.TestCase):
    def test_positive_control_real_m3v2(self):
        r = check_release(REAL)                                  # read-only
        self.assertEqual(set(r["files"]), set(RELEASE_FILES + OPTIONAL_RELEASE_FILES) | {"ledger.json"})
        self.assertEqual(set(artifact_digests(REAL)), set(r["files"]) | {"manifest.json"})
        with tempfile.TemporaryDirectory(dir=TMP) as td:
            out, back = Path(td) / "pkg", Path(td) / "back"
            delivery.package(REAL, out, level=1)
            delivery.unpack(out, back)
            self.assertEqual(sorted(p.name for p in back.iterdir()), sorted(p.name for p in REAL.iterdir()))
            for p in REAL.iterdir():
                self.assertEqual(canon.digest_bytes((back / p.name).read_bytes()), canon.digest_bytes(p.read_bytes()))


if __name__ == "__main__":
    unittest.main()
