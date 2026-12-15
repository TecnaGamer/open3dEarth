"""CITY-1 real-data check (skipped when the WEB-3 chunk outputs are absent): the streaming stitch of the s2x2v2 chunk
outputs (converted to chunk stores) writes the same site bytes as the WEB-3 stitch, with a fraction of its memory."""
from __future__ import annotations

import filecmp
import os
import shutil
import tempfile
import unittest
from pathlib import Path

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
RUN = DATA / "web3" / "chunks" / "s2x2v2"
REPO = Path(__file__).resolve().parents[2]
REGION = REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"


def _same_tree(a: Path, b: Path) -> list:
    out = []
    cmp = filecmp.dircmp(a, b)
    out += [f"only {x}" for x in cmp.left_only + cmp.right_only]
    out += [f"diff {x}" for x in cmp.diff_files + cmp.funny_files]
    for d in cmp.common_dirs:
        out += _same_tree(a / d, b / d)
    return out


@unittest.skipUnless((RUN / "run.json").is_file() and (DATA / "cache/three-0.147.0").is_dir(),
                     "WEB-3 s2x2v2 chunk outputs not present")
class StreamIdentityReal(unittest.TestCase):
    def test_stream_equals_web3_stitch(self):
        from compiler.web import chunks as C, stream as ST
        with tempfile.TemporaryDirectory(dir=DATA / "city1" if (DATA / "city1").is_dir() else None) as td:
            td = Path(td)
            work = td / "work"
            work.mkdir()
            shutil.copyfile(RUN / "run.json", work / "run.json")
            (work / "texcache").symlink_to(RUN / "texcache")
            for c in ("c00", "c10", "c01", "c11"):
                ST.store_from_pickle(RUN / f"{c}.owned.pkl", work / f"{c}.o3cs")
            deny = str(DATA / "private" / "denylist.json")
            three = str(DATA / "cache" / "three-0.147.0")
            old = C.stitch(RUN, REGION, td / "old", deny, three, log=lambda *_: None)
            new = ST.stitch_streamed(work, REGION, td / "new", deny, three, DATA, log=lambda *_: None)
            self.assertEqual(old["build"], new["build"])
            self.assertEqual(_same_tree(td / "old", td / "new"), [])
            # memory is measured in separate processes (research/places/city1/DESIGN_NOTES.md section 9): this process
            # also held the WEB-3 pickles, so its high-water mark says nothing about the stitch


if __name__ == "__main__":
    unittest.main()
