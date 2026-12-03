"""Source adapter interface and the synthetic adapter (no real data in M0).

An adapter turns one declared input into normalized observations and relations in a declared frame. It never
assigns feature IDs and never decides ownership.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

import numpy as np

from . import canon
from .coordinates import FrameError, LocalFrame, dequantize_ecef, quantize_ecef
from .observations import Kind, Observation, Provenance, ProvenanceError, Relation


class SourceAdapter(Protocol):
    adapter_id: str
    adapter_version: str

    def declared_inputs(self) -> list: ...      # [{"name", "digest", "size"}]
    def frame(self) -> LocalFrame: ...
    def observations(self) -> list: ...         # [Observation]
    def relations(self) -> list: ...            # [Relation]


class AdapterError(ValueError):
    pass


# ---- shape builders (pure integer/IEEE arithmetic; no libm) ------------------------------------------------------
def _grid(shape: dict):
    x0, y0, cell = shape["x0_mm"], shape["y0_mm"], shape["cell_mm"]
    nx, ny = shape["nx"], shape["ny"]
    xs = np.arange(nx + 1, dtype=np.int64) * cell + x0
    ys = np.arange(ny + 1, dtype=np.int64) * cell + y0
    gx, gy = np.meshgrid(xs, ys, indexing="xy")              # (ny+1, nx+1)
    h = shape["height"]
    if h["type"] == "flat":
        z = np.full(gx.shape, float(h["z_mm"]))
    elif h["type"] == "bump":
        r2 = ((gx - h["cx_mm"]) ** 2 + (gy - h["cy_mm"]) ** 2).astype(np.float64)   # exact ints < 2^53
        R2 = float(h["r_mm"]) ** 2
        t = np.maximum((R2 - r2) / R2, 0.0)
        z = float(h["h_mm"]) * t * t + float(h.get("base_mm", 0))
    else:
        raise AdapterError(f"unknown height type {h['type']}")
    verts = np.stack([gx.ravel() / 1000.0, gy.ravel() / 1000.0, z.ravel() / 1000.0], axis=1)
    tris = []
    for j in range(ny):
        for i in range(nx):
            cx0, cy0 = x0 + i * cell, y0 + j * cell
            if any(c[0] <= cx0 and cx0 + cell <= c[2] and c[1] <= cy0 and cy0 + cell <= c[3]
                   for c in shape.get("cuts", [])):
                continue
            v00 = j * (nx + 1) + i
            v10, v01, v11 = v00 + 1, v00 + nx + 1, v00 + nx + 2
            tris += [(v00, v10, v11), (v00, v11, v01)]
    tris = np.array(tris, dtype=np.int64).reshape(-1, 3)
    used = np.unique(tris)
    remap = np.full(len(verts), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    return verts[used], remap[tris]


def _profile_z(profile, s):
    if len(profile) == 1:
        return profile[0][1]
    for (s0, z0), (s1, z1) in zip(profile, profile[1:]):
        if s0 <= s <= s1:
            return z0 + (z1 - z0) * (s - s0) / (s1 - s0)
    raise AdapterError(f"station {s} outside profile")


def _strip(shape: dict):
    s0, s1, step = shape["s0_mm"], shape["s1_mm"], shape["step_mm"]
    prof = shape.get("profile", [[s0, 0]])
    stations = sorted(set(list(range(s0, s1, step)) + [s1] + [p[0] for p in prof if s0 < p[0] < s1]))
    c, hw = shape["c_mm"], shape["half_width_mm"]
    verts = []
    for s in stations:
        z = _profile_z(prof, s)
        for off in (-hw, hw):
            x, y = (s, c + off) if shape["axis"] == "x" else (c + off, s)
            verts.append((x / 1000.0, y / 1000.0, z / 1000.0))
    tris = []
    for k in range(len(stations) - 1):
        a, b, cc, d = 2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 3
        tris += [(a, cc, d), (a, d, b)]
    return np.array(verts, dtype=np.float64), np.array(tris, dtype=np.int64)


SHAPES = {"grid": _grid, "strip": _strip}


class SyntheticAdapter:
    """Reads a fixture spec (JSON, schema o3e.fixture/1)."""
    adapter_id = "synthetic"
    adapter_version = "synthetic@1"

    def __init__(self, spec_path: Path):
        self.path = Path(spec_path)
        self.raw = self.path.read_bytes()
        self.spec = canon.migrate(json.loads(self.raw))
        self._frame = LocalFrame.from_record(self.spec["frame"])
        self._prov = {}
        for sid, s in sorted(self.spec["sources"].items()):
            try:
                self._prov[sid] = Provenance(source_id=sid, source_version=s.get("source_version", ""),
                                             vintage=s.get("vintage", ""), retrieved=s.get("retrieved", ""),
                                             licence_id=s.get("licence_id", ""), attribution=s.get("attribution", ""),
                                             processing=tuple(s.get("processing", [])) + (self.adapter_version,),
                                             terms=tuple(s.get("terms", [])))
            except ProvenanceError as e:
                raise ProvenanceError(f"source {sid}: {e}") from None

    def declared_inputs(self) -> list:
        """Input identity = digest of the order-normalized spec. features/relations are sets (keyed by source and
        external key), so a reordered file has the same identity; the shuffle test proves the adapter output, and
        hence every product, depends only on this normalized content."""
        norm = dict(self.spec)
        norm["features"] = sorted(self.spec["features"], key=lambda f: canon.canonical_bytes(f))
        norm["relations"] = sorted(self.spec.get("relations", []), key=lambda r: canon.canonical_bytes(r))
        return [{"name": f"fixture:{self.spec['name']}", "digest": canon.digest_obj(norm)}]

    def frame(self) -> LocalFrame:
        return self._frame

    def _positions(self, local_m: np.ndarray) -> np.ndarray:
        enc = self.spec.get("encoding", "local_f64")
        if enc == "local_f64":
            return self._frame.local_to_ecef_q(local_m)
        if enc == "ecef_float32":
            # Simulates a source decoder that delivers ABSOLUTE ECEF as float32; must be rejected.
            ecef32 = dequantize_ecef(self._frame.local_to_ecef_q(local_m)).astype(np.float32)
            return quantize_ecef(ecef32)
        raise FrameError(f"unknown encoding {enc}")

    def observations(self) -> list:
        out = []
        for f in self.spec["features"]:
            if f["source"] not in self._prov:
                raise ProvenanceError(f"feature {f['key']} references undeclared source {f['source']}")
            verts, tris = SHAPES[f["shape"]["type"]](f["shape"])
            out.append(Observation(external_key=f["key"], feature_class=f["class"], kind=Kind(f["kind"]),
                                   frame_digest=self._frame.digest, positions_q=self._positions(verts),
                                   triangles=tris, provenance=self._prov[f["source"]],
                                   attributes=tuple(sorted(f.get("attributes", {}).items()))))
        return out

    def relations(self) -> list:
        out = []
        for r in self.spec.get("relations", []):
            src = r["source"]
            if src not in self._prov:
                raise ProvenanceError(f"relation references undeclared source {src}")
            for end in ("over", "under"):
                if ":" not in r[end]:
                    raise AdapterError(f"relation {end} must be 'source_id:external_key'")
            out.append(Relation(kind=r["kind"], over=tuple(r["over"].split(":", 1)),
                                under=tuple(r["under"].split(":", 1)), min_clearance_mm=r["min_clearance_mm"],
                                evidence=Kind(r["evidence"]), provenance=self._prov[src]))
        return out
