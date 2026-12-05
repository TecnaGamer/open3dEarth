"""PERF-1 measurement hooks: exclusive wall / CPU / RSS per labelled compiler stage.

Low-overhead wrappers (a few microseconds per call) around a CURATED list of coarse functions (<= a few thousand calls
per compile). Not used together with cProfile / tracemalloc (those run in separate processes, see run_region.py).

Accounting: a stack of active labels; time between events is charged to the top-of-stack label (exclusive time);
wall = perf_counter, cpu = process_time (user+sys, all threads of this process). A sampler thread records the process
RSS (/proc/self/statm) every SAMPLE_S and charges the max to the current top-of-stack label.
"""
from __future__ import annotations

import importlib
import os
import threading
import time
from functools import wraps

SAMPLE_S = 0.02
_PAGE = os.sysconf("SC_PAGE_SIZE")

# label -> (subsystem, [targets]) ; target = "module:Class.attr" or "module:func"
SPEC = [
    # --- ingestion / adapters
    ("ingest.declared_inputs", "ingestion", ["compiler.real.pipeline_real:declared_inputs"]),
    ("ingest.load_bgt", "ingestion", ["compiler.real.sources:load_bgt"]),
    ("ingest.load_nwb", "ingestion", ["compiler.real.sources:load_nwb"]),
    ("ingest.load_3dbag", "ingestion", ["compiler.real.sources:load_3dbag"]),
    ("ingest.load_dtm", "ingestion", ["compiler.real.sources:load_dtm"]),
    ("ingest.load_deck_fits", "ingestion", ["compiler.real.scene:load_deck_fits"]),
    ("ingest.load_nvdb_objects", "ingestion", ["compiler.real.sources_no:load_nvdb_objects"]),
    ("ingest.load_nvdb_segments", "ingestion", ["compiler.real.sources_no:load_nvdb_segments"]),
    ("ingest.load_osm", "ingestion", ["compiler.real.sources_no:load_osm"]),
    ("ingest.scene_load", "ingestion", ["compiler.real.scene:SceneBuilder.load",
                                         "compiler.real.scene_no:NorwaySceneBuilder.load"]),
    ("ingest.geodesy_converter", "ingestion", ["compiler.real.pipeline_real:make_converter"]),
    # --- partition / topology
    ("scene.partition_levels", "partition", ["compiler.real.scene:SceneBuilder.partition_levels"]),
    ("scene.partition_core", "partition", ["compiler.real.scene:SceneBuilder._partition",
                                           "compiler.real.meshing:conform_partition"]),
    # --- terrain
    ("terrain.build_ground", "terrain", ["compiler.real.scene:SceneBuilder.build_ground",
                                         "compiler.real.scene_no:NorwaySceneBuilder.build_ground"]),
    ("terrain.adaptive_field", "terrain", ["compiler.real.terrain_adaptive:prepare_field",
                                           "compiler.real.terrain_adaptive:build_adaptive_field"]),
    ("terrain.prepare_wrapper", "terrain", ["compiler.real.terrain_adaptive:prepare"]),
    ("terrain.refine_cells", "terrain", ["compiler.real.terrain_adaptive:refine_cells"]),
    ("terrain.refine_lines", "terrain", ["compiler.real.terrain_adaptive:refine_lines"]),
    ("terrain.build_tin", "terrain", ["compiler.real.terrain_tin:build_tin"]),
    ("terrain.mark_shading", "terrain", ["compiler.real.terrain_adaptive:mark_shading"]),
    ("terrain.terrain_tiles_no", "terrain", ["compiler.real.scene_no:NorwaySceneBuilder._terrain_tiles"]),
    # --- decks / bridges / refline
    ("bridges.build_decks", "bridges", ["compiler.real.scene:SceneBuilder.build_decks",
                                        "compiler.real.scene_no:NorwaySceneBuilder.build_decks"]),
    ("bridges.make_comp", "bridges", ["compiler.real.scene:SceneBuilder._make_comp"]),
    ("bridges.refine_landings_no", "bridges", ["compiler.real.scene_no:NorwaySceneBuilder.refine_landings"]),
    ("bridges.piers", "bridges", ["compiler.real.scene:SceneBuilder._plan_pier", "compiler.real.scene:SceneBuilder._pier",
                                  "compiler.real.scene_no:NorwaySceneBuilder.build_piers"]),
    ("bridges.elevated_abutment", "bridges", ["compiler.real.scene:SceneBuilder._elevated",
                                              "compiler.real.scene:SceneBuilder._abutment",
                                              "compiler.real.scene_no:NorwaySceneBuilder._deck"]),
    ("bridges.tunnels_no", "bridges", ["compiler.real.scene_no:NorwaySceneBuilder.build_tunnels",
                                       "compiler.real.scene_no:NorwaySceneBuilder._bore",
                                       "compiler.real.scene_no:NorwaySceneBuilder._portal"]),
    ("bridges.refline_apply", "bridges", ["compiler.real.scene_refline:apply"]),
    # --- roads / kerbs / water / other area features (compose remainder is charged to the compose label)
    ("roads.build_roads_no", "roads", ["compiler.real.scene_no:NorwaySceneBuilder.build_roads",
                                       "compiler.real.scene_no:NorwaySceneBuilder._road"]),
    ("roads.kerbs_emit", "roads", ["compiler.real.kerbs:emit"]),
    ("roads.nwb", "roads", ["compiler.real.scene:SceneBuilder._nwb"]),
    ("compose.water_no", "roads", ["compiler.real.scene_no:NorwaySceneBuilder._water"]),
    ("compose.remainder", "roads", ["compiler.real.scene:SceneBuilder.compose",
                                    "compiler.real.scene_no:NorwaySceneBuilder.compose"]),
    ("relations", "roads", ["compiler.real.scene:SceneBuilder._relations",
                            "compiler.real.scene_no:NorwaySceneBuilder._relations_no"]),
    # --- buildings
    ("buildings", "buildings", ["compiler.real.scene:SceneBuilder._plan_building",
                                "compiler.real.scene:SceneBuilder._plan_building_bands",
                                "compiler.real.scene:SceneBuilder._building",
                                "compiler.real.scene_no:NorwaySceneBuilder._plan_building_no",
                                "compiler.real.scene_no:NorwaySceneBuilder._building_no",
                                "compiler.real.scene_no:NorwaySceneBuilder.building_cands"]),
    # --- vegetation / instances
    ("instances.apply", "vegetation_instances", ["compiler.real.assets.instances:apply"]),
    # --- scene blob + conversion
    ("scene.encode", "scene_blob_convert", ["compiler.real.pipeline_real:encode_scene"]),
    ("scene.decode", "scene_blob_convert", ["compiler.real.pipeline_real:decode_scene"]),
    # --- identity / terms
    ("terms.gate", "identity_terms", ["compiler.terms:gate"]),
    ("identity.reconcile", "identity_terms", ["compiler.identity:IdentityLedger.reconcile"]),
    ("identity.load_ledger", "identity_terms", ["compiler.workspace:load_ledger"]),
    # --- per-feature records, gate, products
    ("feature_records", "feature_records", ["compiler.products:feature_record", "compiler.products:parse_feature"]),
    ("ownership_gate", "ownership_gate", ["compiler.ownership_exact:validate"]),
    ("product.features_arrow", "products", ["compiler.products:features_product"]),
    ("product.visual_glb", "products", ["compiler.real.products_real:visual_glb"]),
    ("product.collision_o3col", "products", ["compiler.real.products_real:collision_o3col"]),
    ("product.provenance", "products", ["compiler.products:provenance_doc"]),
    ("product.instances_arrow", "products", ["compiler.product_formats:instances_arrow",
                                             "compiler.real.assets.instances:instance_rows"]),
    ("product.assets_materials", "products", ["compiler.real.assets.library:assets_glb",
                                              "compiler.real.materials:materials_doc"]),
    ("commit_generation", "commit", ["compiler.build:commit_generation", "compiler.real.pipeline_real:commit_generation"]),
    ("cas.put", "store_io", ["compiler.store:CAS.put"]),
    ("build.run", "build_dispatch", ["compiler.build:Builder.run"]),
]

SUBSYSTEM_ORDER = ["ingestion", "partition", "terrain", "bridges", "roads", "buildings", "vegetation_instances",
                   "scene_blob_convert", "identity_terms", "feature_records", "ownership_gate", "products", "commit",
                   "store_io", "build_dispatch", "other_unlabelled"]


def rss_bytes() -> int:
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * _PAGE
    except OSError:
        return 0


class Recorder:
    def __init__(self):
        self.lock = threading.Lock()
        self.stack = []                     # labels
        self.t_wall = time.perf_counter()
        self.t_cpu = time.process_time()
        self.t0_wall, self.t0_cpu = self.t_wall, self.t_cpu
        self.acc = {}                       # label -> dict(wall, cpu, calls, rss_peak, rss_in_max)
        self.sub_of = {}
        self.unresolved = []
        self.stop = False
        self.rss_trace = []                 # (t, rss, label) every 0.5 s (thinned)
        self._th = None

    def _row(self, label):
        r = self.acc.get(label)
        if r is None:
            r = self.acc[label] = {"wall_s": 0.0, "cpu_s": 0.0, "calls": 0, "rss_peak": 0, "rss_at_enter": 0}
        return r

    def _charge(self):
        w, c = time.perf_counter(), time.process_time()
        lab = self.stack[-1] if self.stack else "other_unlabelled"
        r = self._row(lab)
        r["wall_s"] += w - self.t_wall
        r["cpu_s"] += c - self.t_cpu
        self.t_wall, self.t_cpu = w, c

    def enter(self, label):
        with self.lock:
            self._charge()
            self.stack.append(label)
            r = self._row(label)
            r["calls"] += 1
            if r["calls"] == 1:
                r["rss_at_enter"] = rss_bytes()

    def exit(self):
        with self.lock:
            self._charge()
            self.stack.pop()

    def sampler(self):
        last = 0.0
        while not self.stop:
            time.sleep(SAMPLE_S)
            rss = rss_bytes()
            lab = self.stack[-1] if self.stack else "other_unlabelled"
            with self.lock:
                r = self._row(lab)
                if rss > r["rss_peak"]:
                    r["rss_peak"] = rss
            t = time.perf_counter() - self.t0_wall
            if t - last >= 0.5:
                last = t
                self.rss_trace.append((round(t, 2), rss, lab))

    def start(self):
        self._th = threading.Thread(target=self.sampler, daemon=True)
        self._th.start()

    def finish(self):
        with self.lock:
            self._charge()
        self.stop = True
        if self._th:
            self._th.join(1)
        sub = {}
        for lab, r in self.acc.items():
            s = self.sub_of.get(lab, "other_unlabelled")
            d = sub.setdefault(s, {"wall_s": 0.0, "cpu_s": 0.0, "calls": 0, "rss_peak": 0})
            d["wall_s"] += r["wall_s"]
            d["cpu_s"] += r["cpu_s"]
            d["calls"] += r["calls"]
            d["rss_peak"] = max(d["rss_peak"], r["rss_peak"])
        total_w = time.perf_counter() - self.t0_wall
        total_c = time.process_time() - self.t0_cpu
        return {"labels": self.acc, "subsystems": sub, "total_wall_s": total_w, "total_cpu_s": total_c,
                "label_subsystem": self.sub_of, "unresolved_targets": self.unresolved, "rss_trace": self.rss_trace}


def _resolve(target):
    mod, _, attr = target.partition(":")
    m = importlib.import_module(mod)
    parts = attr.split(".")
    owner = m
    for p in parts[:-1]:
        owner = getattr(owner, p)
    return owner, parts[-1]


def install(rec: Recorder):
    for label, sub, targets in SPEC:
        rec.sub_of[label] = sub
        for t in targets:
            try:
                owner, name = _resolve(t)
                orig = owner.__dict__[name] if isinstance(owner, type) else getattr(owner, name)
            except (ImportError, AttributeError, KeyError):
                rec.unresolved.append(t)
                continue
            if isinstance(orig, (staticmethod, classmethod)):
                rec.unresolved.append(t + " (static/classmethod skipped)")
                continue

            def mk(orig, label):
                @wraps(orig)
                def w(*a, **k):
                    rec.enter(label)
                    try:
                        return orig(*a, **k)
                    finally:
                        rec.exit()
                return w
            setattr(owner, name, mk(orig, label))
    # Builder.run additionally split by action name (scene / feature:* / ownership ...) is not needed: the inner
    # labelled functions are what we want; build.run only keeps its own overhead (action-key hashing, CAS).
