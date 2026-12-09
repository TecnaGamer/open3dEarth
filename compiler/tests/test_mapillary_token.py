"""The saved Mapillary token: private file, refused when others can read it. Uses a made-up value only."""
import importlib.util
import os
import stat
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "mapillary_fetch", Path(__file__).resolve().parents[2] / "tools" / "acquire" / "mapillary_fetch.py")
MF = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MF)


class Token(unittest.TestCase):
    def test_saved_private_read_back_and_refused_when_loose(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cfg" / "token"
            self.assertIsNone(MF.read_token(p))
            p.parent.mkdir()
            p.write_text("old")
            os.chmod(p, 0o644)
            MF.save_token("made-up-value", p)
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
            self.assertEqual(MF.read_token(p), "made-up-value")
            os.chmod(p, 0o640)
            with self.assertRaises(SystemExit):
                MF.read_token(p)


if __name__ == "__main__":
    unittest.main()
