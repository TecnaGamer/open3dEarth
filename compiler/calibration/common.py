"""CAL-1/CAL-2 shared helpers: block split, integer medians, canonical facts bytes. Pure integer/median arithmetic."""
from __future__ import annotations

import hashlib
import json

BLOCK_M = 150
HELD_MOD = 3


def block_of(x: float, y: float) -> tuple:
    import math
    return (math.floor(x / BLOCK_M), math.floor(y / BLOCK_M))


def is_heldout(region: str, x: float, y: float) -> bool:
    bx, by = block_of(x, y)
    return int(hashlib.sha256(f"{region}:{bx}:{by}".encode()).hexdigest()[:8], 16) % HELD_MOD == 0


def median2(vals) -> int:
    """Twice the median of integers (exact)."""
    s = sorted(int(v) for v in vals)
    n = len(s)
    if n == 0:
        raise ValueError("median of empty")
    return 2 * s[n // 2] if n % 2 else s[n // 2 - 1] + s[n // 2]


def round_to(m2: int, q: int) -> int:
    """Round (m2/2) to a multiple of q, half up, integers only."""
    return ((m2 + q) // (2 * q)) * q


def canonical_bytes(obj) -> bytes:
    def chk(o, p="$"):
        if isinstance(o, float):
            raise ValueError(f"float in facts at {p}")
        if isinstance(o, dict):
            for k, v in o.items():
                chk(v, p + "." + str(k))
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o):
                chk(v, f"{p}[{i}]")
    chk(obj)
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
