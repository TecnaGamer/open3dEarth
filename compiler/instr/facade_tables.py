"""INSTR-2: the data tables the reader-side facade expander needs, exported from the adapter (single source of truth).

The JS expander (compiler/instr/js/facade_expand.mjs) is a port of the adapter's emission code (facade.Facades._build
and the element builders it calls, the wall pieces, the library's material renaming). It needs a few tables that live
in the adapter: atlas cell rectangles, wall repeat sizes, the library's stone cells and repeat, and constants. This
module writes them as canonical JSON (floats via repr, so JS parses the identical doubles) together with a sha256 so a
reader can refuse tables that do not match the ones its expander was tested with.

  <py> -I -B -c "import sys; sys.path.insert(0, '<repo>'); from compiler.instr import facade_tables as T; T.main()"
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / "js" / "facade_tables.json"
KIND = "o3e-facade-tables@1"


def tables() -> dict:
    sys.path[:0] = [str(REPO / "compiler" / "adapters")]
    from beamng import facade as FA
    from beamng import facade_tex as FT
    from beamng import matlib as ML
    cells = {n: list(FT.cell_uv(n)) for n in sorted(FT.CELLS)}
    return {
        "kind": KIND,
        "style_version": FA.STYLE_VERSION,
        "cells": cells,
        "wall_repeat": {n: list(map(float, FT.ALL_WALLS[n][3])) for n in sorted(FT.ALL_WALLS)},
        "oriel_wall_repeat": {n: list(map(float, FT.WALL_TYPES[n][3])) for n in sorted(FT.WALL_TYPES)},
        "stone_boxes": [[c, s0, t0, s1, t1] for c, s0, t0, s1, t1 in ML.STONE_BOXES],
        "const": {"MAT_DETAIL": FA.MAT_DETAIL, "MAT_ROOF": FA.MAT_ROOF, "WALL_PREFIX": "o3e_v_gen_wall_",
                  "LIB_PREFIX": ML.PREFIX, "ROOF_REPEAT": ML.ROOF_REPEAT, "MATCH_COS": FA.MATCH_COS,
                  "PLANE_TOL": FA.PLANE_TOL, "BAND_MULLION_W": FA.BAND_MULLION_W, "ORIEL_CAP": list(FA.ORIEL_CAP),
                  "ORIEL_REVEAL": FA.ORIEL_REVEAL, "OPENINGS": list(FA.OPENINGS)},
    }


def canonical(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


def main():
    doc = tables()
    raw = canonical(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(raw + b"\n")
    print(f"{OUT}: {len(raw)} bytes sha256 {hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
