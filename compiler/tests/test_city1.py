"""CITY-1 fail-first tests (research/places/city1/DESIGN_NOTES.md): chunk store, streaming L0 ground, packs-only scan,
scheduler signals / watchdog / load / disk / orphans, chunk names, city plan, crop rule status, crop verification, facade
truth subset and frames, the WEB-5 gate in chunks, OSM pre-cut. On the HEAD before CITY-1 these fail (missing modules,
functions or behaviour)."""
from __future__ import annotations

import json
import math
import os
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]


class StoreTests(unittest.TestCase):
    def test_lossless_round_trip(self):
        from compiler.web import store as S
        a64 = np.array([0.1, -0.0, 1e300, np.nan, 3.0, np.inf], np.float64)
        f32 = np.array([1.5, -2.25, 0.0], np.float64)               # exactly float32: stored narrow, restored as float64
        big = np.array([2 ** 40, -5], np.int64)
        small = np.array([[1, 2, 3]], np.int64)
        obj = {"a": a64, "f": f32, "big": big, "small": small, "u8": np.arange(5, dtype=np.uint8),
               "nested": [("mat", f32, None, f32.astype(np.float32), small)], "s": "text", "n": 3}
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.o3cs"
            S.write_store(p, {"meta": obj, "l2/0_0": [1, 2]})
            st = S.Store(p)
            back = st.get("meta")
            for k in ("a", "f", "big", "small", "u8"):
                self.assertEqual(back[k].dtype, obj[k].dtype)
                self.assertEqual(back[k].shape, obj[k].shape)
                self.assertTrue(np.array_equal(back[k].view(np.uint8), obj[k].view(np.uint8)), k)
            self.assertEqual(back["nested"][0][0], "mat")
            self.assertEqual(back["nested"][0][3].dtype, np.float32)
            self.assertEqual(st.names("l2/"), ["l2/0_0"])
            self.assertIsNone(st.get("absent"))

    def test_damage_refused(self):
        from compiler.web import store as S
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.o3cs"
            S.write_store(p, {"meta": {"x": np.arange(1000.0) / 7}})
            raw = bytearray(p.read_bytes())
            raw[10] ^= 0xFF
            p.write_bytes(bytes(raw))
            with self.assertRaises(S.StoreError):
                S.Store(p).get("meta")
            p.write_bytes(bytes(raw[:-3]))
            with self.assertRaises(S.StoreError):
                S.Store(p)

    def test_no_partial_file_on_error(self):
        from compiler.web import store as S
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.o3cs"
            with self.assertRaises(Exception):
                S.write_store(p, {"meta": {"bad": np.array([object()], dtype=object)}})
            self.assertEqual(list(Path(td).iterdir()), [])


def _ground_rel(seed=3, n=40):
    """a release-like feature list: overlapping ground triangles of two classes (some ties) + one building"""
    rng = np.random.default_rng(seed)
    feats = []
    for k in range(n):
        c = rng.uniform(0, 1200, 2)
        pos = np.column_stack([c + rng.uniform(-90, 90, (6, 2)), rng.uniform(0, 5, 6)])
        tris = np.array([[0, 1, 2], [3, 4, 5], [0, 2, 4]])
        cls = ("terrain", "road", "footway")[k % 3]
        feats.append((cls, f"m{k % 4}", pos, tris))
    return feats


class StreamGroundTests(unittest.TestCase):
    def test_l0_ground_equals_ground_grid_without_ties(self):
        """the streamed L0 ground (per 512 m block) gives the same quads as build.ground_grid when no same-priority
        ties with different materials exist (one material per class here)"""
        from compiler.web import build as WB, stream as ST
        feats = [(cls, cls + "_mat", pos, tris) for cls, _, pos, tris in _ground_rel()]
        conv = {"chunk": "c00", "features": feats, "materials": {}, "l2": {}, "amats": {}, "attribution": {}}
        secs = ST.sections_from_owned(conv)
        allpos = np.concatenate([f[2] for f in feats])
        lo, hi = allpos.min(axis=0), allpos.max(axis=0)
        old = WB.ground_grid({"features": feats}, (lo[0], lo[1], hi[0], hi[1]))

        class Fake:
            def __init__(self, s):
                self.s = s

            def get(self, n):
                return self.s.get(n)
        stores = [Fake(secs)]
        gsets = [{n for n in secs if n.startswith("g/")}]
        xs, ys = ST._lattice(lo, hi)
        got = {}
        for cx in range(-1, 2):
            for cy in range(-1, 2):
                for m, P, T in ST.l0_ground(stores, gsets, xs, ys, (cx, cy)):
                    got.setdefault(m, []).append((P, T))
        want = {}
        for m, P, T in old:
            cen = P[T].mean(axis=1)
            keys = np.floor(cen[:, :2] / WB.L0_M).astype(np.int64)
            for key in sorted({tuple(k) for k in keys.tolist()}):
                sel = (keys[:, 0] == key[0]) & (keys[:, 1] == key[1])
                used, tt = WB._keep_tris(P, T, sel)
                want.setdefault(m, []).append((P[used], tt))
        self.assertEqual(sorted(got), sorted(want))
        for m in want:
            a = np.concatenate([p for p, _ in want[m]])
            b = np.concatenate([p for p, _ in got[m]])
            self.assertTrue(np.array_equal(a, b), m)

    def test_tie_break_is_global_order(self):
        """two same-priority triangles of different materials cover the point: the later one (chunk rank, then order)"""
        from compiler.web import stream as ST
        T = np.array([[[0, 0, 1], [10, 0, 1], [0, 10, 1]], [[0, 0, 2], [10, 0, 2], [0, 10, 2]]], np.float64)
        cand = (T, np.array([1, 1]), np.array([[0, 5], [1, 0]]), np.array(["a", "b"], object))
        z, m = ST._sample(np.array([[2.0, 2.0]]), cand)
        self.assertEqual((z[0], m[0]), (2.0, "b"))
        cand = (T[::-1], np.array([1, 1]), np.array([[1, 0], [0, 5]]), np.array(["b", "a"], object))
        z, m = ST._sample(np.array([[2.0, 2.0]]), cand)
        self.assertEqual((z[0], m[0]), (2.0, "b"))


class ScanPacksOnlyTests(unittest.TestCase):
    def _site(self, td, packs_only=True, tamper=None):
        import zlib
        from compiler.web import gltf
        site = Path(td) / "site"
        base = site / "tiles/a/b"
        base.mkdir(parents=True)
        lib = {"base:building": {"color": [0.5, 0.5, 0.5], "roughness": 1.0, "metalness": 0.0, "double": True,
                                 "flat": True, "under": False, "maps": {}}}
        pos = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], np.float32)
        nodes, blobs = [], {}
        for nid in ("0_0_0", "1_0_0"):
            glb = gltf.write_tile([{"mat": "base:building", "pos": pos, "nrm": None, "uv": None,
                                    "idx": np.array([0, 1, 2])}], lib)
            blobs[nid] = zlib.compress(glb, 9)
        head = {"tiles": {}}
        off = 64
        for nid, z in blobs.items():
            head["tiles"][nid] = [off, len(z)]
            nodes.append({"id": nid, "lvl": int(nid[0]), "pack": "packs/0_0.o3p", "off": off, "len": len(z)})
            off += len(z)
        hj = json.dumps(head, separators=(",", ":")).encode()
        hj = hj + b" " * (64 - 8 - len(hj))
        body = b"".join(blobs.values())
        if tamper == "drop":
            nodes.append({"id": "2_0_0", "lvl": 2, "pack": "packs/0_0.o3p", "off": 0, "len": 1})
        (base / "packs").mkdir()
        (base / "packs/0_0.o3p").write_bytes(b"O3P1" + len(hj).to_bytes(4, "little") + hj + body)
        if not packs_only:
            for n in nodes:
                n["file"] = f"t/{n['id']}.glbz"
            (base / "t").mkdir()
            for nid, z in blobs.items():
                (base / f"t/{nid}.glbz").write_bytes(z)
            if tamper == "mixed":
                del nodes[0]["file"]
        (base / "index.json").write_text(json.dumps({"nodes": nodes, "views": []}))
        (base / "materials.json").write_text(json.dumps(lib))
        return site

    def test_packs_only_scan(self):
        from compiler.web import scan
        from compiler.web.zone import Zone
        with tempfile.TemporaryDirectory() as td:
            st = scan.scan_site(self._site(td), Zone(None), None)
            self.assertEqual((st["tiles"], st["pack_tiles"]), (2, 2))
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(scan.ScanError):
                scan.scan_site(self._site(td, tamper="drop"), Zone(None), None)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(scan.ScanError):
                scan.scan_site(self._site(td, packs_only=False, tamper="mixed"), Zone(None), None)
        with tempfile.TemporaryDirectory() as td:
            st = scan.scan_site(self._site(td, packs_only=False), Zone(None), None)
            self.assertEqual((st["tiles"], st["pack_tiles"]), (2, 2))


class FakeTable:
    pass


class SchedulerTests(unittest.TestCase):
    def _table(self, td, names):
        from compiler.web import chunks as C
        t = C.JobTable(Path(td) / "jobs.json", max_attempts=2, log=lambda *_: None)
        t.init(names, "plan")
        return t

    def test_watchdog_releases_newest_job_not_counted(self):
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            t = self._table(td, ["a", "b"])
            started, mem = [], {"v": 50000.0}

            def work(name, token, stop):
                started.append(name)
                out = Path(td) / f"{name}.out"
                if len(started) == 2 and name == "b":
                    mem["v"] = 1000.0                       # memory falls while both run
                t0 = time.time()
                while time.time() - t0 < 3:
                    if stop.is_set():
                        mem["v"] = 50000.0
                        raise C.JobStopped()
                    time.sleep(0.05)
                out.write_text(name)
                return out, {}
            summ = C.run_jobs(t, work, workers=2, poll_s=0.05, mem_fn=lambda: mem["v"], mem_job_mb=100,
                              mem_reserve_mb=100, mem_floor_mb=2000, log=lambda *_: None)
            self.assertEqual(summ["done"], 2)
            self.assertEqual(summ["scheduler"]["released_low_memory"], 1)
            jobs = t.read()["jobs"]
            self.assertEqual(jobs["b"]["attempts"], 1)          # the release was not counted
            self.assertEqual(started.count("b"), 2)

    def test_load_and_disk_admission(self):
        from compiler.web import chunks as C
        self.assertEqual(C.load_allowed(4, 0, 2.0, lambda: 0.0, ncpu=16), 4)
        self.assertEqual(C.load_allowed(4, 0, 2.0, lambda: 12.0, ncpu=16), 2)
        self.assertEqual(C.load_allowed(4, 2, 2.0, lambda: 16.0, ncpu=16), 2)
        self.assertEqual(C.load_allowed(4, 0, 2.0, lambda: 40.0, ncpu=16), 1)
        self.assertEqual(C.load_allowed(3, 0, 2.0, None), 3)
        with tempfile.TemporaryDirectory() as td:
            t = self._table(td, ["a"])
            from types import SimpleNamespace
            from compiler.web.diskbudget import DiskBudget, HOME_FLOOR
            t.budget = DiskBudget(td, device=lambda _: 1, pool=lambda _: 1,
                                  statvfs=lambda _: SimpleNamespace(f_bavail=HOME_FLOOR + 10 * 2**20, f_frsize=1))
            t.requests = {"a": 100 * 2**20}
            summ = C.run_jobs(t, lambda *a: (_ for _ in ()).throw(AssertionError("claimed")), workers=1, poll_s=0.02,
                              mem_fn=lambda: 1e9, max_wait_s=0.2, log=lambda *_: None)
            self.assertEqual(summ["status"], "disk_floor")
            self.assertEqual(summ["pending"], 1)
            self.assertGreater(summ["scheduler"]["waits_disk"], 0)

    def test_signal_stops_and_releases(self):
        """SIGTERM in build_run's handler: the running step's session is stopped, the job released (not counted)"""
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            t = self._table(td, ["a"])
            stop = threading.Event()
            pidf = Path(td) / "a.step.json"

            def work(name, token, ev):
                C.run_cmd(["sleep", "30"], td, Path(td) / "a.log", None, None, ev, pidf)
                return Path(td) / "never", {}
            th = threading.Timer(0.6, stop.set)
            th.start()
            t0 = time.time()
            summ = C.run_jobs(t, work, workers=1, poll_s=0.05, stop_event=stop, mem_fn=lambda: 1e9, log=lambda *_: None)
            self.assertLess(time.time() - t0, 10)
            self.assertEqual(summ["pending"], 1)
            self.assertEqual(t.read()["jobs"]["a"]["attempts"], 0)
            self.assertFalse(pidf.exists())

    def test_kill_orphans_only_own_session(self):
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            p = subprocess.Popen(["sleep", "60"], start_new_session=True)
            try:
                pf = Path(td) / "x.step.json"
                pf.write_text(json.dumps({"boot_id": C._boot_id(), "pid": p.pid, "start": C._proc_start(p.pid) + 1}))   # a reused pid
                self.assertEqual(C.kill_orphans(pf, wait_s=1), 0)
                self.assertIsNone(p.poll())
                pf.write_text(json.dumps({"boot_id": C._boot_id(), "pid": p.pid, "start": C._proc_start(p.pid)}))
                self.assertGreaterEqual(C.kill_orphans(pf, wait_s=5), 1)
                p.wait(timeout=10)
                self.assertFalse(pf.exists())
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()

    def test_atomic_write_no_tmp_on_failure(self):
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            orig = os.replace
            try:
                os.replace = lambda *a: (_ for _ in ()).throw(OSError(28, "No space left on device"))
                with self.assertRaises(OSError):
                    C.atomic_write(Path(td) / "x.json", b"{}")
            finally:
                os.replace = orig
            self.assertEqual(list(Path(td).iterdir()), [])


class PlanTests(unittest.TestCase):
    def test_duplicate_names_refused(self):
        from compiler.web import chunks as C
        with self.assertRaises(C.ChunkError):
            C.check_unique([{"name": "c1_11"}, {"name": "c1_11"}])
        with self.assertRaises(C.ChunkError):
            C.check_unique([{"name": "../x"}])
        C.check_unique([{"name": "c1_11"}, {"name": "c11_1"}])

    def test_wide_grid_names_unique(self):
        from compiler.web import chunks as C
        r = json.loads((REPO / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
        b = r["bbox_mm"]
        r["bbox_mm"] = [b[0] - 1500000, b[1], b[0] + 1500000, b[1] + 1000000]
        ch = C.plan_grid(r, 11, 2, 128.0)
        names = [c["name"] for c in ch]
        self.assertEqual(len(set(names)), 22)
        self.assertIn("c10_1", names)

    def test_city_plan_partition_and_config(self):
        from compiler.web import city as CT
        cfg = CT.load_config()
        self.assertEqual(cfg["flags"]["privacy_zone"], "off")
        self.assertTrue(cfg["flags"]["stable_seed"] and cfg["flags"]["facade_truth"])
        r = CT.plan(density_file=None)
        self.assertGreater(r["estimate"]["chunks"], 100)
        self.assertTrue(r["terms"]["publishable"])      # owner accepted window_crop 2026-12-15
        self.assertTrue(all(row["core_m"] in (512, 768, 1024) for row in r["table"]))
        with tempfile.TemporaryDirectory() as td:
            bad = dict(cfg, flags=dict(cfg["flags"], privacy_zone="on"))
            (Path(td) / "c.json").write_text(json.dumps(bad))
            with self.assertRaises(CT.CityError):
                CT.load_config(Path(td) / "c.json")
            bad = dict(cfg, workers=6)
            (Path(td) / "c.json").write_text(json.dumps(bad))
            with self.assertRaises(CT.CityError):
                CT.load_config(Path(td) / "c.json")

    def test_density_picks_core_size(self):
        from compiler.web import city as CT
        cfg = CT.load_config()
        self.assertEqual([CT.core_size(cfg, x) for x in (0.9, 0.6, 0.3, 0.1, 0.0)], [512, 512, 768, 1024, 1024])

    def test_crop_rule_status(self):
        from compiler.web import chunks as C
        st = C.crop_terms_status()
        self.assertEqual(st["status"], "REVIEWED")        # owner accepted window_crop 2026-12-15
        self.assertTrue(st["publishable"])
        doc = json.loads(C.DERIVED_PRODUCTS.read_text())
        self.assertIn("window_crop", doc["accepted"])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "d.json"
            p.write_text(json.dumps(dict(doc, accepted={})))     # fail-first: without the acceptance it is held
            old = C.DERIVED_PRODUCTS
            try:
                C.DERIVED_PRODUCTS = p
                st = C.crop_terms_status()
                self.assertEqual(st["status"].split()[0], "LOCAL-PROOF")
                self.assertFalse(st["publishable"])
            finally:
                C.DERIVED_PRODUCTS = old


class InputsTests(unittest.TestCase):
    def test_verify_crops(self):
        import rasterio
        from rasterio.transform import from_origin
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for name in C.RASTER_INPUTS:
                a = np.arange(100 * 80, dtype=np.float32).reshape(80, 100)
                with rasterio.open(d / f"{name}.tif", "w", driver="GTiff", width=100, height=80, count=1,
                                   dtype="float32", crs="EPSG:6347", transform=from_origin(1000, 2080, 1, 1)) as ds:
                    ds.write(a, 1)
                C.crop_raster(d / f"{name}.tif", [1010000, 2010000, 1050000, 2060000], d / "c" / f"{name}.tif")
            region = {"inputs": {n: {"path": f"{n}.tif"} for n in C.RASTER_INPUTS}}
            creg = {"inputs": {n: {"path": f"c/{n}.tif"} for n in C.RASTER_INPUTS}}
            C.verify_crops(region, {}, creg, d)
            with rasterio.open(d / "c/dtm.tif", "r+") as ds:
                b = ds.read(1)
                b[3, 3] += 1
                ds.write(b, 1)
            with self.assertRaises(C.ChunkError):
                C.verify_crops(region, {}, creg, d)

    def test_osm_precrop_keeps_whole_elements_in_order(self):
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            from pyproj import Transformer
            t = Transformer.from_crs(6347, 4326, always_xy=True)
            lon, lat = t.transform(362500.0, 4349500.0)
            far_lon, far_lat = t.transform(372500.0, 4349500.0)
            els = [{"type": "node", "id": 1, "lat": lat, "lon": lon},
                   {"type": "node", "id": 2, "lat": far_lat, "lon": far_lon},
                   {"type": "way", "id": 3, "bounds": {"minlat": lat - 0.1, "minlon": lon - 0.1, "maxlat": lat + 0.1,
                                                      "maxlon": lon + 0.1}, "geometry": []},
                   {"type": "relation", "id": 4, "members": []}]
            (d / "osm.json").write_text(json.dumps({"version": 0.6, "elements": els}))
            region = {"crs_epsg": 6347, "inputs": {"osm": {"path": "osm.json"}}}
            ch = [{"name": "c00", "box_mm": [362000000, 4349000000, 363000000, 4350000000]}]
            out = C.osm_precrop(region, ch, d, d / "osm", 500.0)
            doc = C.load_osm_doc(out["c00"])
            self.assertEqual([e["id"] for e in doc["elements"]], [1, 3, 4])
            self.assertEqual(doc["version"], 0.6)


class FacadeChunkTests(unittest.TestCase):
    def _truth(self, d: Path):
        bs, IN, P, N, UV, T = [], [], [], [], [], []
        for fid, nseg in (("f1", 1), ("f2", 2), ("f3", 1)):
            segs = [{"n": [1, 0], "d": 0.0, "phase": 0.0, "ntri": 1} for _ in range(nseg)]
            IN.append(np.full(9 * nseg + 9, float(len(bs))))
            P.append(np.full(3 * 4, float(len(bs))))
            N.append(np.zeros(3 * 4))
            UV.append(np.zeros(2 * 4))
            T.append(np.array([0, 1, 2, 0, 2, 3], np.uint32))
            bs.append({"fid": fid, "segs": segs, "nrw": 1, "nrr": 0, "mats": {}, "roof": None, "roof_seen": False,
                       "out": [{"mat": f"m_{fid}", "nv": 4, "nt": 2}], "layout": {"walls": []}})
        d.mkdir(parents=True, exist_ok=True)
        np.concatenate(IN).tofile(d / "in.f64")
        np.concatenate(P).tofile(d / "outP.f64")
        np.concatenate(N).tofile(d / "outN.f64")
        np.concatenate(UV).tofile(d / "outUV.f64")
        np.concatenate(T).astype("<u4").tofile(d / "outT.u32")
        (d / "truth.json").write_text(json.dumps({"stone_repeat": [1, 1], "uv_scale": {}, "buildings": bs}))

    def test_subset_truth(self):
        from compiler.instr import facade_file as F
        from compiler.web import chunks as C
        with tempfile.TemporaryDirectory() as td:
            self._truth(Path(td) / "t")
            self.assertEqual(C.subset_truth(Path(td) / "t", {"f2"}, Path(td) / "s"), 1)
            b, _ = F.load_truth(Path(td) / "s")
            self.assertEqual([x["fid"] for x in b], ["f2"])
            self.assertTrue(np.all(np.concatenate(b[0]["segs"]) == 1.0))
            self.assertTrue(np.all(np.fromfile(Path(td) / "s/outP.f64", "<f8") == 1.0))
            self.assertEqual(C.facade_used_mats(Path(td) / "t", {"f1", "f3"}), {"m_f1", "m_f3"})

    def test_frame_gl_rigid_and_identity(self):
        from compiler.web import chunks as C
        r = json.loads((REPO / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
        self.assertIsNone(C.frame_gl(r, r))
        cr = dict(r, bbox_mm=[r["bbox_mm"][0], r["bbox_mm"][1], r["bbox_mm"][0] + 300000, r["bbox_mm"][1] + 300000])
        f = C.frame_gl(r, cr)
        m4 = np.asarray(f).reshape(4, 4).T
        self.assertLess(np.abs(m4[:3, :3] @ m4[:3, :3].T - np.eye(3)).max(), 1e-12)
        _, fr = C.region_frame(r)
        _, fc = C.region_frame(cr)
        M, t = C.frame_map(fc, fr)
        p = np.array([[12.0, -40.0, 7.0]])
        g = C._apply_frame(f, np.array([[p[0, 0], p[0, 2], -p[0, 1]]]))
        q = p @ M.T + t
        self.assertLess(np.abs(g - np.array([[q[0, 0], q[0, 2], -q[0, 1]]])).max(), 1e-9)

    def test_scan_requires_frame_requirement(self):
        """an index with framed facade objects must require o3e-facade-frame@1 (an older reader refuses the site)"""
        from compiler.web import scan
        idx = {"requires": ["o3e-facades-o3i@1"], "facades": {"tables": "instr/facade_tables.json", "tables_sha256": "x"},
               "nodes": [{"id": "2_0_0", "lvl": 2, "fac": {"file": "f/2_0_0.o3i.br", "frame": [1.0] * 16}}]}
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(scan.ScanError) as cm:
                scan.scan_facades(Path(td), Path(td), idx, None, None)
            self.assertIn("requirement", str(cm.exception))

    def test_facade_dump_continue_mode(self):
        src = (REPO / "compiler/instr/facade_dump.py").read_text()
        self.assertIn('argv[0] == "--continue"', src)
        self.assertIn("if CONTINUE:", src)

    def test_reader_knows_frames(self):
        js = (REPO / "compiler/web/static/reader.js").read_text()
        self.assertIn("'o3e-facade-frame@1'", js)
        self.assertIn("n.fac.frame", js)


class GateTests(unittest.TestCase):
    def test_chunk_gate_accepts_web5_inputs(self):
        """the chunk gate = build_site's gate: an accepted photo section passes, the strict gate refuses it"""
        from compiler.web import chunks as C, scan
        with tempfile.TemporaryDirectory() as td:
            rep = {"waterfront": {"input": {"licence_class": "PRIVATE"}, "licence_class": "PRIVATE"}}
            strict = scan.open_only_problems(rep, None)
            if not strict:
                self.skipTest("fixture report is open-only under this scan version")
            self.assertEqual(C.chunk_gate(rep, Path(td), photo_sections=(), photo_fact_sources=()), strict)
            self.assertEqual(C.chunk_gate(rep, Path(td)), scan.open_only_problems(
                rep, None, accept=("waterfront", "pavilions.facts", "plaza_paving"), accept_fact_sources=()))


class SiteLocalTests(unittest.TestCase):
    def test_site_local_equals_frame_inside_extent(self):
        from compiler.web import chunks as C
        r = json.loads((REPO / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
        conv, fr = C.region_frame(r)
        q = conv.to_ecef_q(np.array([[362400.0, 4349200.0, 3.0], [362800.0, 4349800.0, -2.0]]))
        self.assertTrue(np.array_equal(C.site_local(fr, q), fr.ecef_q_to_local(q)))
        far = conv.to_ecef_q(np.array([[352500.0, 4339500.0, 0.0]]))
        self.assertGreater(np.abs(C.site_local(fr, far)).max(), 8192)


def test_city_refuses_ops_before_planning(tmp_path, monkeypatch):
    import pytest
    from compiler.web import city
    region = city.frame_region(city.load_config())
    region["inputs"] = {"ordinary": {"kind": "osm"}, "edits": {"kind": "ops"}}
    path = tmp_path / "region.json"
    path.write_text(json.dumps(region))
    monkeypatch.setattr(city, "plan_cores", lambda *a: pytest.fail("entered planning with ops"))
    with pytest.raises(city.CityError, match="ops"):
        city.city_build(city.DEFAULT, path, tmp_path / "work", tmp_path, "python")


def test_city_pinned_checkout_resume(tmp_path, monkeypatch):
    """Exercise the real version lock and job table without moving any actual git refs."""
    import pytest
    from types import SimpleNamespace
    from compiler.web import chunks as C
    region = REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"
    grid = C.plan_grid(json.loads(region.read_text()), 2, 2, 128)
    work, pin, main = (tmp_path / n for n in ("work", "pin", "main"))
    pin.mkdir()
    heads = {pin: "a" * 40, main: "a" * 40}
    monkeypatch.setattr(C, "REPO", pin)
    monkeypatch.setattr(os, "statvfs", lambda _: SimpleNamespace(f_bavail=200_000_000_000, f_frsize=1))
    monkeypatch.setattr(C.subprocess, "run", lambda cmd, **kw: SimpleNamespace(stdout=heads[Path(cmd[2])]))
    monkeypatch.setattr(C, "chunk_region", lambda *a: ({}, []))

    def scratch(root, *args):
        (root / "repo").mkdir()
        return root / "repo"

    monkeypatch.setattr(C, "scratch_repo", scratch)
    seen, messages = [], []
    scheduler = C.run_jobs

    def schedule(table, fn, **kw):
        def store(name, token, stop):
            seen.append(name)
            out = work / (name + ".o3cs")
            out.write_bytes(b"done")
            return out, {}
        return scheduler(table, store, **kw)

    monkeypatch.setattr(C, "run_jobs", schedule)
    opts = dict(chunks=grid, snap=False, store=True, version_lock=True, poll_s=0.01)

    def run():
        return C.build_run(region, 2, 2, 128, work, tmp_path, "python", [], city=opts, log=messages.append)

    run()
    heads[main] = "b" * 40
    assert run()["jobs"]["done"] == len(seen) == 4
    assert any(heads[pin] in msg for msg in messages)
    heads[pin] = heads[main]
    with pytest.raises(C.ChunkError, match="another chunk plan"):
        run()


def test_orphan_boot_identity(tmp_path, monkeypatch):
    import pytest
    from compiler.web import chunks as C
    pf = tmp_path / "step.json"
    signals = []
    monkeypatch.setattr(C, "kill_session", lambda *args: signals.append(args) or 1)
    rec = dict(pid=os.getpid(), start=C._proc_start(os.getpid()), boot_id="previous-boot")
    pf.write_text(json.dumps(rec))
    assert C.kill_orphans(pf, wait_s=0) == 0
    assert not signals and not pf.exists()
    rec.pop("boot_id")
    pf.write_text(json.dumps(rec))
    with pytest.raises(C.ChunkError, match="boot"):
        C.kill_orphans(pf, wait_s=0)
    assert not signals and pf.exists()


def test_run_cmd_records_boot(tmp_path, monkeypatch):
    from compiler.web import chunks as C
    pf = tmp_path / "step.json"
    records = []
    write = C.atomic_write

    def capture(path, data):
        records.append(json.loads(data))
        write(path, data)

    monkeypatch.setattr(C, "atomic_write", capture)
    C.run_cmd(["true"], tmp_path, tmp_path / "step.log", pidfile=pf)
    assert records[0]["boot_id"] == Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    assert not pf.exists()


if __name__ == "__main__":
    unittest.main()
