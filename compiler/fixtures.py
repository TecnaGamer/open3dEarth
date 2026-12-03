"""Synthetic fixture specs (source of truth for compiler/fixtures/*.json; regenerate with
`python3 -I compiler fixtures --write`). All lengths are integer millimetres in the pinned local frame.
Fixtures are test inputs, not showcase regions."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from . import canon

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"

# Pinned output of coordinates.frame_from_geodetic(52.0, 4.5, 0.0) (libm evaluated once; never recomputed).
FRAME = {"schema": "o3e.frame", "schema_version": 1,
         "origin_q": [514173212660, 40466309440, 655727440099],
         "basis_hex": ["-0x1.415e532398e49p-4", "0x1.fe6bf2e2660afp-1", "0x0.0p+0",
                       "-0x1.9237bfb00eda9p-1", "-0x1.fa7bcd1d6c7f7p-5", "0x1.3b37fb1bdc939p-1",
                       "0x1.3a3f38dc93428p-1", "0x1.8bb556cb1f241p-5", "0x1.9376253f463d2p-1"],
         "max_extent_mm": 8192000,
         "crs": {"crs_id": "EPSG:4978", "horizontal_datum": "WGS 84", "realization": "G2296",
                 "vertical_reference": "WGS 84 ellipsoid", "unit": "m", "epoch": "2024.0", "quantum_exp": -17}}

SOURCES = {
    "syn-dem": {"source_version": "1", "vintage": "2026-12-01", "retrieved": "synthetic", "licence_id": "CC0-1.0",
                "attribution": "Synthetic terrain fixture (open3dearth M0)", "processing": ["synthetic.generate@1"],
                "terms": ["o3e.synthetic-fixture@1"]},
    "syn-roads": {"source_version": "1", "vintage": "2026-12-01", "retrieved": "synthetic", "licence_id": "CC0-1.0",
                  "attribution": "Synthetic road fixture (open3dearth M0)", "processing": ["synthetic.generate@1"],
                  "terms": ["o3e.synthetic-fixture@1"]},
}

M = 1000  # mm per metre


def _terrain(cuts=(), height=None):
    return {"key": "terrain/1", "source": "syn-dem", "class": "terrain", "kind": "OBSERVED",
            "shape": {"type": "grid", "x0_mm": -100 * M, "y0_mm": -100 * M, "cell_mm": 5 * M, "nx": 40, "ny": 40,
                      "height": height or {"type": "flat", "z_mm": 0}, "cuts": [list(c) for c in cuts]}}


def _strip(key, cls, kind, axis, s0, s1, c=0, hw=5 * M, profile=None, attrs=None, step=5 * M):
    sh = {"type": "strip", "axis": axis, "s0_mm": s0, "s1_mm": s1, "c_mm": c, "half_width_mm": hw, "step_mm": step}
    if profile:
        sh["profile"] = profile
    f = {"key": key, "source": "syn-roads", "class": cls, "kind": kind, "shape": sh}
    if attrs:
        f["attributes"] = attrs
    return f


def _spec(name, features, relations=(), **extra):
    s = {"schema": "o3e.fixture", "schema_version": 1, "name": name, "frame": FRAME,
         "sources": copy.deepcopy(SOURCES), "features": features, "relations": list(relations)}
    s.update(extra)
    return s


def flat_terrain():
    return _spec("flat_terrain", [_terrain()])


def stacked_crossing():
    """Bridge (deck at +6.5 m) over a road; same XY, different Z; declared crossing with 4.5 m clearance."""
    ramp_s = [[-100 * M, 0], [-40 * M, 0], [-15 * M, 6500]]
    ramp_n = [[15 * M, 6500], [40 * M, 0], [100 * M, 0]]
    feats = [
        # M0-S2: terrain beside the ramp feet is cut too. A ramp edge that rises from 0 next to terrain would be a
        # step fading from 0, which the exact ownership gate rejects (construction rule, ADR-reassessment 1a.5)
        _terrain(cuts=[(-100 * M, -5 * M, 100 * M, 5 * M), (-5 * M, 35 * M, 5 * M, 100 * M),
                       (-5 * M, -100 * M, 5 * M, -35 * M), (-10 * M, -40 * M, -5 * M, -35 * M),
                       (5 * M, -40 * M, 10 * M, -35 * M), (-10 * M, 35 * M, -5 * M, 40 * M),
                       (5 * M, 35 * M, 10 * M, 40 * M)]),
        _strip("road/lower", "road", "OBSERVED", "x", -100 * M, 100 * M, attrs={"width_mm": 10 * M}),
        _strip("road/upper-s", "road", "OBSERVED", "y", -100 * M, -15 * M, profile=ramp_s),
        _strip("bridge/deck", "bridge_deck", "INFERRED", "y", -15 * M, 15 * M, profile=[[-15 * M, 6500]],
               attrs={"deck_top_mm": 6500}),
        _strip("road/upper-n", "road", "OBSERVED", "y", 15 * M, 100 * M, profile=ramp_n),
    ]
    rel = [{"kind": "crossing", "source": "syn-roads", "over": "syn-roads:bridge/deck",
            "under": "syn-roads:road/lower", "min_clearance_mm": 4500, "evidence": "OBSERVED"}]
    return _spec("stacked_crossing", feats, rel)


def at_grade_crossing():
    feats = [
        _terrain(cuts=[(-100 * M, -5 * M, 100 * M, 5 * M), (-5 * M, -100 * M, 5 * M, 100 * M)]),
        _strip("road/A-w", "road", "OBSERVED", "x", -100 * M, -5 * M),
        _strip("road/A-e", "road", "OBSERVED", "x", 5 * M, 100 * M),
        _strip("road/B-s", "road", "OBSERVED", "y", -100 * M, -5 * M),
        _strip("road/B-n", "road", "OBSERVED", "y", 5 * M, 100 * M),
        # M0-S2: one station per junction side, so its edges carry exactly the road ends' vertices (no T-junction)
        _strip("junction/1", "junction", "PROCEDURAL", "x", -5 * M, 5 * M, step=10 * M),
    ]
    return _spec("at_grade_crossing", feats)


def tunnel_hill():
    """Sketch: road at z=0 passes under a 30 m polynomial hill; terrain cut where cover < 6 m (cutting)."""
    hill = {"type": "bump", "cx_mm": 0, "cy_mm": 0, "r_mm": 80 * M, "h_mm": 30 * M}
    feats = [
        # M0-S2: terrain beside the approach roads is cut where the hill rises from 0 (no fading step; see above)
        _terrain(cuts=[(-100 * M, -5 * M, -55 * M, 5 * M), (55 * M, -5 * M, 100 * M, 5 * M),
                       (-80 * M, 5 * M, -55 * M, 10 * M), (-80 * M, -10 * M, -55 * M, -5 * M),
                       (55 * M, 5 * M, 80 * M, 10 * M), (55 * M, -10 * M, 80 * M, -5 * M)], height=hill),
        _strip("road/west", "road", "OBSERVED", "x", -100 * M, -55 * M),
        _strip("tunnel/1", "tunnel_road", "INFERRED", "x", -55 * M, 55 * M),
        _strip("road/east", "road", "OBSERVED", "x", 55 * M, 100 * M),
    ]
    rel = [{"kind": "crossing", "source": "syn-roads", "over": "syn-dem:terrain/1", "under": "syn-roads:tunnel/1",
            "min_clearance_mm": 5000, "evidence": "INFERRED"}]
    return _spec("tunnel_hill", feats, rel)


# ---- deliberately invalid fixtures ------------------------------------------------------------------------------
def invalid_double_ownership():
    s = at_grade_crossing()
    s["name"] = "invalid_double_ownership"
    s["features"] = [s["features"][0],
                     _strip("road/A", "road", "OBSERVED", "x", -100 * M, 100 * M),
                     _strip("road/B", "road", "OBSERVED", "y", -100 * M, 100 * M)]   # both claim the junction
    return s


def invalid_collapsed_stack():
    s = stacked_crossing()
    s["name"] = "invalid_collapsed_stack"
    for f in s["features"]:
        if f["key"] in ("road/upper-s", "bridge/deck", "road/upper-n"):
            f["shape"]["profile"] = [[f["shape"]["s0_mm"], 0]]                    # height-per-XY collapse
    return s


def invalid_float32_absolute():
    s = flat_terrain()
    s["name"] = "invalid_float32_absolute"
    s["encoding"] = "ecef_float32"
    return s


def invalid_missing_provenance():
    s = stacked_crossing()
    s["name"] = "invalid_missing_provenance"
    s["sources"]["syn-roads"]["licence_id"] = ""
    del s["sources"]["syn-roads"]["attribution"]
    return s


def invalid_reused_id():
    s = at_grade_crossing()
    s["name"] = "invalid_reused_id"
    s["features"][4]["key"] = "road/B-s"                                           # same external ID twice
    return s


VALID = ["flat_terrain", "stacked_crossing", "at_grade_crossing", "tunnel_hill"]
INVALID = ["invalid_double_ownership", "invalid_collapsed_stack", "invalid_float32_absolute",
           "invalid_missing_provenance", "invalid_reused_id"]


def build(name: str) -> dict:
    if name not in VALID + INVALID:
        raise KeyError(name)
    return globals()[name]()


def encode(spec: dict) -> bytes:
    return json.dumps(spec, sort_keys=True, indent=1).encode("utf-8") + b"\n"


def path(name: str) -> Path:
    return FIXTURE_DIR / f"{name}.json"


def write_all():
    from .store import atomic_write_bytes
    for n in VALID + INVALID:
        canon.canonical_bytes(build(n))      # must be canonical-encodable (no floats)
        atomic_write_bytes(path(n), encode(build(n)))
