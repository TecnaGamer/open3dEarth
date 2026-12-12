"""The one place the adapter reads JSON files that come from outside the release (building shapes, facade
observations, street and furniture specs and their sources, replacement index). Invariant: no such file is read past a
size limit, and nothing it yields holds a non-finite number or an absurdly long integer. Value ranges and indices are
each loader's own business, on top of this."""
from __future__ import annotations

import json
import math
from pathlib import Path

MAX_SPEC_BYTES = 16 * 2**20         # spec files (largest real one: 0.2 MB)
MAX_SOURCE_BYTES = 256 * 2**20      # the open-data files a spec names (largest real one: 1.8 MB)
MAX_INT_CHARS = 20                  # 64-bit ids fit


class SpecError(ValueError):
    pass


def read_bytes(path, limit=None) -> bytes:
    """At most `limit` bytes of the file; a longer file is refused without reading the rest."""
    limit = MAX_SPEC_BYTES if limit is None else limit
    with open(path, "rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise SpecError(f"{Path(path).name}: larger than the {limit} byte limit")
    return raw


def parse(raw: bytes, name: str, no_duplicates: bool = False):
    """Strict JSON: NaN, Infinity, overflowing floats, over-long integers and over-deep nesting are refused."""
    def bad(tok):
        raise SpecError(f"{name}: non-finite or oversized number {tok[:32]!r}")

    def num(tok):
        v = float(tok)
        return v if math.isfinite(v) else bad(tok)

    def whole(tok):
        return int(tok) if len(tok) <= MAX_INT_CHARS else bad(tok)
    def pairs(items):                    # ACC-8: a repeated key silently drops the earlier value in a plain parse
        d = {}
        for k, v in items:
            if k in d:
                raise SpecError(f"{name}: duplicate key {k!r}")
            d[k] = v
        return d
    try:
        return json.loads(raw, parse_constant=bad, parse_float=num, parse_int=whole,
                          **({"object_pairs_hook": pairs} if no_duplicates else {}))
    except RecursionError:
        raise SpecError(f"{name}: nested too deeply") from None
    except SpecError:
        raise
    except ValueError as e:
        raise SpecError(f"{name}: not valid JSON: {e}") from None
