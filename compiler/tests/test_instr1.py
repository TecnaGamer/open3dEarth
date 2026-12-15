"""INSTR-1 prototype instruction format: fail-first rejection of corrupted / truncated / unknown-version streams and
bit-exact round trips (synthetic, plus the Fells fixture from the data root when present).

Run: <data>/envs/py/bin/python -I -B -m unittest compiler.tests.test_instr1   (from the repo root, with sys.path set)
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import unittest
import zlib
from pathlib import Path

import numpy as np

from compiler.instr import codec as C, container as K, grid as G, mesh as M, records as R
from compiler.instr.codec import InstrError

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
REPO = Path(__file__).resolve().parents[2]
KNOWN = frozenset({b"META", b"MESH", b"FACD"})


def _mesh_bytes(seed=0):
    rng = np.random.default_rng(seed)
    P = rng.integers(-50000, 50000, (300, 3))
    T = rng.integers(0, 300, (500, 3))
    V, T2, _ = M.canon(P, T)
    return M.encode(V, T2), V, T2


def _file(extra=()):
    mb, _, _ = _mesh_bytes()
    chunks = [{"type": b"META", "payload": b'{"schema":"o3e.instr"}', "codec": C.RAW},
              {"type": b"MESH", "payload": mb, "codec": C.ZSTD, "level": 2, "x": 1, "y": -2},
              {"type": b"FACD", "payload": R.encode_records({"a": [1, 2.5, "x"]}), "codec": C.DEFLATE, "level": 2}]
    return K.write(chunks + list(extra))


def _refix_crc(buf: bytearray):
    """Recompute the header CRC after a deliberate edit, so the test reaches the deeper check."""
    n = struct.unpack_from("<I", buf, 16)[0]
    crc = zlib.crc32(bytes(buf[:20]) + bytes(buf[24:64]) + bytes(buf[64:64 + 64 * n])) & 0xFFFFFFFF
    struct.pack_into("<I", buf, 20, crc)
    return buf


class Varints(unittest.TestCase):
    def test_roundtrip_and_canonical(self):
        v = np.array([0, 1, 127, 128, 16383, 16384, 2 ** 53 - 1], np.uint64)
        self.assertTrue(np.array_equal(C.uvarint_decode(C.uvarint_encode(v)), v))
        s = np.array([-(2 ** 51), -1, 0, 1, 2 ** 51])
        self.assertTrue(np.array_equal(C.svarint_decode(C.svarint_encode(s)), s))

    def test_rejects_overlong_truncated_and_unsafe(self):
        with self.assertRaises(InstrError):
            C.uvarint_decode(b"\x80\x00")             # overlong zero
        with self.assertRaises(InstrError):
            C.uvarint_decode(b"\x80\x80")             # truncated
        with self.assertRaises(InstrError):
            C.uvarint_encode(np.array([2 ** 53], np.uint64))
        with self.assertRaises(InstrError):
            C.uvarint_decode(b"\xff" * 8 + b"\x01")   # too long


class Container(unittest.TestCase):
    def test_roundtrip(self):
        buf = _file()
        f = K.read(buf, KNOWN)
        self.assertEqual([e["type"] for e in f["chunks"]], [b"META", b"MESH", b"FACD"])   # sorted (level, y, x, type)
        mesh = next(e for e in f["chunks"] if e["type"] == b"MESH")
        _, V, T = _mesh_bytes()
        V2, T2, _ = M.decode(mesh["payload"])
        self.assertTrue(np.array_equal(V2, V) and np.array_equal(T2, T))
        self.assertEqual(buf, _file())                # deterministic bytes

    def test_root_digest_codec_independent(self):
        mb, _, _ = _mesh_bytes()
        a = K.write([{"type": b"MESH", "payload": mb, "codec": C.ZSTD}])
        b = K.write([{"type": b"MESH", "payload": mb, "codec": C.DEFLATE}])
        self.assertNotEqual(a, b)
        self.assertEqual(a[32:64], b[32:64])

    def test_truncated_rejected_at_every_length(self):
        buf = _file()
        for n in list(range(0, 80)) + list(range(len(buf) - 40, len(buf))):
            with self.assertRaises(InstrError, msg=f"length {n}"):
                K.read(buf[:n], KNOWN)

    def test_every_single_byte_corruption_rejected(self):
        buf = _file()
        for i in range(len(buf)):
            b = bytearray(buf)
            b[i] ^= 0x01
            with self.assertRaises(InstrError, msg=f"byte {i}"):
                K.read(bytes(b), KNOWN)

    def test_unknown_major_and_flags_rejected(self):
        b = bytearray(_file())
        struct.pack_into("<H", b, 8, 1)
        with self.assertRaisesRegex(InstrError, "major"):
            K.read(bytes(_refix_crc(b)), KNOWN)
        b = bytearray(_file())
        struct.pack_into("<I", b, 12, 4)
        with self.assertRaisesRegex(InstrError, "flags"):
            K.read(bytes(_refix_crc(b)), KNOWN)

    def test_higher_minor_with_unknown_ancillary_chunk_is_read(self):
        extra = {"type": b"ZFUT", "payload": b"future", "codec": C.RAW, "critical": False}
        b = bytearray(_file([extra]))
        struct.pack_into("<H", b, 10, 9)
        f = K.read(bytes(_refix_crc(b)), KNOWN)
        fut = [e for e in f["chunks"] if e["type"] == b"ZFUT"]
        self.assertEqual(len(fut), 1)
        self.assertFalse(fut[0]["known"])
        self.assertNotIn("payload", fut[0])

    def test_unknown_critical_chunk_rejected(self):
        buf = _file([{"type": b"ZFUT", "payload": b"future", "codec": C.RAW, "critical": True}])
        with self.assertRaisesRegex(InstrError, "critical"):
            K.read(buf, KNOWN)

    def test_trailing_and_padding(self):
        with self.assertRaises(InstrError):
            K.read(_file() + b"\0", KNOWN)

    def test_digest_mismatch_detected_even_with_valid_crc(self):
        b = bytearray(_file())
        f = K.read_table(bytes(b), KNOWN)
        e = next(e for e in f["chunks"] if e["type"] == b"META")   # RAW codec: flip a payload byte
        b[e["offset"]] ^= 0x20
        with self.assertRaisesRegex(InstrError, "CRC"):            # stored-bytes CRC first
            K.read(bytes(b), KNOWN)
        k = f["chunks"].index(e)                                   # forge the stored CRC and the table CRC too
        struct.pack_into("<I", b, 64 + 64 * k + 20, zlib.crc32(bytes(b[e["offset"]:e["offset"] + e["stored"]])))
        with self.assertRaisesRegex(InstrError, "digest"):        # the raw-payload digest still refuses it
            K.read(bytes(_refix_crc(b)), KNOWN)

    def test_duplicate_chunk_refused_by_writer(self):
        with self.assertRaises(InstrError):
            K.write([{"type": b"MESH", "payload": b"a"}, {"type": b"MESH", "payload": b"b"}])


class Layers(unittest.TestCase):
    def test_mesh_rejects_bad_streams(self):
        mb, _, _ = _mesh_bytes()
        for cut in (1, 5, len(mb) // 2, len(mb) - 1):
            with self.assertRaises(InstrError):
                M.decode(mb[:cut])
        with self.assertRaises(InstrError):
            M.decode(mb + b"\0")

    def test_mesh_canon_is_idempotent(self):
        _, V, T = _mesh_bytes(3)
        V2, T2, _ = M.canon(V, T)
        self.assertTrue(np.array_equal(V2, V) and np.array_equal(T2, T))

    def test_grid_roundtrip_with_holes(self):
        rng = np.random.default_rng(5)
        h = np.cumsum(rng.integers(-30, 30, (40, 33)), axis=1)
        m = rng.random((40, 33)) > 0.3
        m[:, 0] = False
        h2, m2, step = G.decode(G.encode(h, m, 1000))
        self.assertEqual(step, 1000)
        self.assertTrue(np.array_equal(m2, m) and np.array_equal(h2[m], h[m]))

    def test_records_exact_types_and_bits(self):
        doc = {"a": [1, 1.0, -0.0, 0.1 + 0.2, 1e-300, 352.6807, None, True, False, "é"],
               "b": [{"x": 1.25, "y": "s"}, {"x": 1.25, "y": "s"}, {"x": 2.5, "y": "t"}], "c": {}}
        out = R.decode_records(R.encode_records(doc))
        self.assertEqual(json.dumps(out), json.dumps(doc))
        self.assertEqual([type(v) for v in out["a"]], [type(v) for v in doc["a"]])
        self.assertEqual(struct.pack("<d", out["a"][3]), struct.pack("<d", doc["a"][3]))
        self.assertEqual(str(out["a"][2]), "-0.0")

    def test_records_rejects_truncation(self):
        b = R.encode_records({"k": [{"u": [1.5, 2.25]}] * 3})
        for cut in range(1, len(b)):
            with self.assertRaises(InstrError, msg=f"cut {cut}"):
                R.decode_records(b[:cut])


@unittest.skipUnless((DATA / "web1/build/facade_layouts.json").is_file(), "Fells facade layouts not present")
class FellsFixture(unittest.TestCase):
    def test_facade_layouts_roundtrip_bytes_exact(self):
        raw = (DATA / "web1/build/facade_layouts.json").read_bytes()
        out = R.decode_records(R.encode_records(json.loads(raw)))
        self.assertEqual((json.dumps(out, separators=(",", ":")) + "\n").encode(), raw)

    def test_l2_tile_meshes_roundtrip(self):
        from compiler.instr import measure
        tdir = DATA / "web1/site/tiles/fellspoint" / measure.BUILD_ID / "t"
        files = sorted(tdir.glob("2_*.glbz"))[:3]
        if not files:
            self.skipTest("web1 tiles not present")
        for f in files:
            for name, P, T, uv in measure.read_l2(f):
                q = np.round(P * 1000).astype(np.int64)
                uvq = np.round(uv * M.UV_Q).astype(np.int64) if uv is not None else None
                V, T2, UV = M.canon(q, T, uvq)
                V3, T3, UV3 = M.decode(M.encode(V, T2, UV))
                self.assertTrue(np.array_equal(V3, V) and np.array_equal(T3, T2), name)
                if UV is not None:
                    self.assertTrue(np.array_equal(UV3, UV), name)
                self.assertLessEqual(np.abs(q - P * 1000).max(), 0.5 + 1e-9)

    def test_v0_file_reads_in_python_and_node(self):
        p = DATA / "instr1/fells_v0.o3i"
        if not p.is_file():
            self.skipTest("run compiler.instr.measure first")
        buf = p.read_bytes()
        from compiler.instr import measure
        known = measure.MESH_TYPES | {b"META", b"ATTR", b"FACD", b"BLDG"}
        f = K.read(buf, known)
        self.assertTrue(all(e["known"] for e in f["chunks"]))
        node = shutil.which("node")
        if node:
            r = subprocess.run([node, str(REPO / "compiler/instr/decode.mjs"), str(p)], capture_output=True, text=True,
                               timeout=300)
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            self.assertEqual(json.loads(r.stdout)["file_bytes"], len(buf))
            bad = bytearray(buf)
            bad[len(bad) // 2] ^= 1
            tmp = DATA / "instr1/_corrupt_probe.o3i"
            tmp.write_bytes(bytes(bad))
            try:
                r = subprocess.run([node, str(REPO / "compiler/instr/decode.mjs"), str(tmp)], capture_output=True,
                                   text=True, timeout=300)
            finally:
                tmp.unlink()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("InstrError", r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main()
