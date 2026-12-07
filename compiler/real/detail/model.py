"""Detail records: ids, evidence, deterministic displacement spec. Pure integer arithmetic (no libm), so the spec is
bit-identical on every platform. Units: q = 2^-17 m; angles are pseudo-angles (16.16 fixed point)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

QPM = 1 << 17
EVIDENCE = ("OBSERVED", "DERIVED", "INFERRED", "PROCEDURAL", "UNKNOWN")
PROPS = ("existence", "position", "geometry", "material")
WOBBLE_MAX_PPM = 1_100_000        # influence radius multiplier bound of the stable shape variation (<= 1.1)
SUB_SEP = "/"


def mm_to_q(mm: int) -> int:
    return (int(mm) * QPM + (500 if mm >= 0 else -500)) // 1000


def canon(obj) -> bytes:
    """Canonical JSON: sorted keys, no floats allowed."""
    def chk(o):
        if isinstance(o, float):
            raise ValueError("float in canonical record")
        if isinstance(o, dict):
            for v in o.values():
                chk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                chk(v)
    chk(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def detail_id(parent_id: str, kind: str, key: str) -> str:
    """Stable id = f(parent feature id, kind, local key). The key is authored/quantised (1 m cell + slot), NOT the
    exact parameters, so changing depth/radius/position inside the cell keeps the id."""
    return "d-" + hashlib.sha256(f"{parent_id}|{kind}|{key}".encode()).hexdigest()[:16]


def local_key(s_mm: int, t_mm: int, slot: int = 0) -> str:
    return f"c{s_mm // 1000}:{t_mm // 1000}:{slot}"


def sub_id(did: str, name: str) -> str:
    return did + SUB_SEP + name


@dataclass(frozen=True)
class Pothole:
    """Localized modification of the parent surface: depression with floor, smooth wall and raised rim."""
    parent_id: str
    key: str
    s_mm: int
    t_mm: int
    radius_mm: int            # wall outer radius (top edge of the depression)
    floor_radius_mm: int
    depth_mm: int
    rim_width_mm: int
    rim_height_mm: int
    evidence: dict            # PROPS -> EVIDENCE value
    basis: str = ""
    source: dict | None = None    # required when any property is OBSERVED: {"dataset", "version", "resolution_mm"}
    kind: str = "pothole"

    @property
    def id(self) -> str:
        return detail_id(self.parent_id, self.kind, self.key)

    def subs(self) -> dict:
        return {sub_id(self.id, n): n for n in ("floor", "wall", "rim")}

    def record(self) -> dict:
        return {"detail_id": self.id, "kind": self.kind, "parent_id": self.parent_id, "key": self.key,
                "s_mm": self.s_mm, "t_mm": self.t_mm, "radius_mm": self.radius_mm,
                "floor_radius_mm": self.floor_radius_mm, "depth_mm": self.depth_mm,
                "rim_width_mm": self.rim_width_mm, "rim_height_mm": self.rim_height_mm,
                "evidence": dict(self.evidence), "basis": self.basis, "source": self.source,
                "sub_features": [{"id": i, "name": n, "evidence": dict(self.evidence)} for i, n in sorted(self.subs().items())],
                "materials": {"floor": "asphalt_base_course", "wall": "asphalt_base_course", "rim": "asphalt"},
                "synthetic": not any(v in ("OBSERVED", "DERIVED") for v in self.evidence.values())}

    # ---- geometry in q -------------------------------------------------------------------------------------------
    def centre_q(self):
        return mm_to_q(self.s_mm), mm_to_q(self.t_mm)

    def influence_q(self) -> int:
        """Conservative radius (q) outside which the displacement is exactly zero."""
        return ((mm_to_q(self.radius_mm + self.rim_width_mm)) * WOBBLE_MAX_PPM + 999_999) // 1_000_000 + 1

    def bbox_q(self):
        cx, cy = self.centre_q()
        r = self.influence_q()
        return cx - r, cy - r, cx + r, cy + r

    def _knots(self):
        b = hashlib.sha256((self.id + "|shape").encode()).digest()[:8]
        return [65536 + (v - 128) * 51 for v in b]

    def disp(self, x: int, y: int):
        """(dz_q, region) at integer point (x, y) in q. region in floor | wall | rim | None. The SPEC."""
        cx, cy = self.centre_q()
        dx, dy = x - cx, y - cy
        ax, ay = abs(dx), abs(dy)
        if ax > self.influence_q() or ay > self.influence_q():
            return 0, None
        r = _isqrt(dx * dx + dy * dy)
        if r > self.influence_q():
            return 0, None
        d = ax + ay
        frac = (ay * 65536) // d if d else 0
        if dx >= 0 and dy >= 0: p = frac
        elif dx < 0 and dy >= 0: p = 65536 + (65536 - frac)
        elif dx < 0: p = 131072 + frac
        else: p = 196608 + (65536 - frac)
        p %= 262144
        k, f = divmod(p, 32768)
        kn = self._knots()
        s = (kn[k] * (32768 - f) + kn[(k + 1) % 8] * f) // 32768
        re = r * 65536 // s                                   # effective radius after stable shape variation
        R, Rf = mm_to_q(self.radius_mm), mm_to_q(self.floor_radius_mm)
        D, W, H = mm_to_q(self.depth_mm), mm_to_q(self.rim_width_mm), mm_to_q(self.rim_height_mm)
        if re <= Rf:
            return -D, "floor"
        if re < R:
            u = (re - Rf) * 65536 // (R - Rf)
            S = ((u * u) >> 16) * (3 * 65536 - 2 * u) >> 16
            return -((D * (65536 - S)) >> 16), "wall"
        if re < R + W:
            v = (re - R) * 65536 // W
            return (H * ((4 * v * (65536 - v)) >> 16)) >> 16, "rim"
        return 0, None


def _isqrt(n: int) -> int:
    import math
    return math.isqrt(n)


# ---- reusable asset (manhole cover) ---------------------------------------------------------------------------------


def asset_mesh(radius_mm: int):
    r = mm_to_q(radius_mm)
    ring = []
    for qd in range(4):
        for c, s in ([(10_000_000, 0), (9238795, 3826834), (7071068, 7071068), (3826834, 9238795)]):
            x, y = (c, s)
            for _ in range(qd):
                x, y = -y, x
            ring.append((x * r // 10_000_000, y * r // 10_000_000))
    return {"verts": [(0, 0)] + ring, "tris": [(0, 1 + i, 1 + (i + 1) % 16) for i in range(16)]}


ASSETS = {"o3e.asset.manhole_cover_600@1": {"radius_mm": 300, "class": "road_furniture", "content": "VISUAL_ONLY",
                                            "collision": "PARENT_SURFACE"},
          "o3e.asset.manhole_cover_600_recessed@1": {"radius_mm": 300, "class": "road_furniture", "content": "PHYSICAL",
                                                     "collision": "OWN_SURFACE"}}


def asset_digest(asset_id: str) -> str:
    a = ASSETS[asset_id]
    return hashlib.sha256(canon({"a": a, "m": asset_mesh(a["radius_mm"])})).hexdigest()


@dataclass(frozen=True)
class Placement:
    """Reusable asset placed on a parent surface: asset id + digest + parent binding (feature id, authored (s,t));
    the transform is DERIVED from the delivered surface at build time (never authored)."""
    parent_id: str
    key: str
    asset_id: str
    s_mm: int
    t_mm: int
    yaw_mdeg: int
    evidence: dict
    basis: str = ""
    source: dict | None = None
    kind: str = "asset"
    recess_mm: int = 0        # > 0 only for OWN_SURFACE assets: the parent is cut and the instance sits this far below it

    @property
    def id(self) -> str:
        return detail_id(self.parent_id, "asset:" + self.asset_id.split("@")[0], self.key)

    def footprint_q(self) -> int:
        return mm_to_q(ASSETS[self.asset_id]["radius_mm"])
