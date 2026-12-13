"""UI-1 mutation check of the security gates: each mutant removes ONE gate in a source file; the test suite must fail.
Run from the repo root under the heavy lock:  flock -w 3000 /tmp/o3e-heavy.lock nice -n 19 <venv python> -B research/places/ui1/mutate.py
Writes research/places/ui1/mutation.json. The original files are restored after every mutant (also on error)."""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRV, API, PRIV = "compiler/ops/ui/server.py", "compiler/ops/api.py", "compiler/ops/ui/privacy.py"
MUTANTS = [
    ("token compare removed", SRV, 'if not isinstance(got, str) or not hmac.compare_digest(got.encode(), sess.token.encode()):', 'if False:'),
    ("token accepted in POST query", SRV, 'if got is None and method == "GET":', 'if got is None:'),
    ("Host check removed", SRV, 'if host not in (f"127.0.0.1:{sess.port}", f"localhost:{sess.port}"):', 'if False:'),
    ("Origin check removed", SRV, 'if origin is not None and origin not in', 'if False and origin not in'),
    ("Sec-Fetch-Site check removed", SRV, 'if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):', 'if False:'),
    ("content type check removed", SRV, '!= "application/json":', '!= "application/json" and False:'),
    ("body cap removed", SRV, 'if n < 0 or n > MAX_BODY:', 'if n < 0:'),
    ("route table normalises paths", SRV, 'if parts.fragment or path not in table:', 'if parts.fragment or __import__("posixpath").normpath(path) not in table:'),
    ("author from browser accepted", SRV, 'if k in req and req[k] != want:', 'if False:'),
    ("base_sha compare removed", API, 'if expected_sha is not None and sha256_hex(raw) != expected_sha:', 'if False:'),
    ("layer flock removed", API, 'fcntl.flock(fd, fcntl.LOCK_EX)', 'pass'),
    ("start: window check removed", SRV, 'if not self.deny.window_clear(self.region["bbox_mm"]):', 'if False:'),
    ("start: denied-key check removed", SRV, 'if any(self.deny.key_denied(f["key"])', 'if False and any(self.deny.key_denied(f["key"])'),
    ("start: in-buffer feature check removed", SRV, 'if (g and self.deny.bbox_denied(g["bbox"]))', 'if False and (g and self.deny.bbox_denied(g["bbox"]))'),
    ("write guard removed", SRV, '        if bad:\n            raise S.OpsError("OPS_NOT_ENABLED"', '        if False:\n            raise S.OpsError("OPS_NOT_ENABLED"'),
    ("denylist pin not compared", PRIV, 'or hashlib.sha256(raw).hexdigest() != pin', 'or False'),
    ("denylist symlink allowed (both layers: is_symlink and O_NOFOLLOW)", PRIV, ('if p.is_symlink():', 'os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK'), ('if False:', 'os.O_RDONLY | os.O_NONBLOCK')),
    ("denylist symlink allowed (is_symlink only: expected to SURVIVE, O_NOFOLLOW is the second layer)", PRIV, 'if p.is_symlink():', 'if False:'),
    ("denylist crs not compared", PRIV, 'if d["crs_epsg"] != region_epsg:', 'if False:'),
    ("zone buffer made open (< instead of <=)", PRIV, 'if _rect_point_dist(x0, y0, x1, y1, e, n) <= r + buf:', 'if _rect_point_dist(x0, y0, x1, y1, e, n) < r + buf:'),
    ("point buffer ignored", PRIV, 'return self._near_rect((x_mm, y_mm, x_mm, y_mm), BUF_POINT_MM)', 'return self._near_rect((x_mm, y_mm, x_mm, y_mm), 0)'),
]


def main():
    res = []
    env = dict(os.environ)
    for name, f, old, new in MUTANTS:
        p = REPO / f
        orig = p.read_text()
        olds, news = (old, new) if isinstance(old, tuple) else ((old,), (new,))
        mutated = orig
        for o, n in zip(olds, news):
            assert mutated.count(o) == 1, (name, o)
            mutated = mutated.replace(o, n)
        try:
            p.write_text(mutated)
            r = subprocess.run([sys.executable, "-B", "-m", "unittest", "compiler.tests.test_ui1", "-f"], cwd=REPO, env=env,
                               capture_output=True, text=True, timeout=900)
            tail = r.stderr.strip().splitlines()
            fail = [ln for ln in tail if ln.startswith(("FAIL:", "ERROR:"))]
            res.append({"mutant": name, "file": f, "killed": r.returncode != 0, "first_failure": fail[:1]})
        except subprocess.TimeoutExpired:
            res.append({"mutant": name, "file": f, "killed": True, "first_failure": ["TIMEOUT (hang counts as detected)"]})
        finally:
            p.write_text(orig)
        print(res[-1], flush=True)
    (REPO / "research/places/ui1/mutation.json").write_text(json.dumps(res, indent=1) + "\n")
    print("killed", sum(r["killed"] for r in res), "of", len(res))


if __name__ == "__main__":
    main()
