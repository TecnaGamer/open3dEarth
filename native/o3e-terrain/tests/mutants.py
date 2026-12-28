"""Each deliberately wrong version of the crate must fail its tests. Works on copies in a scratch folder.
python -I native/o3e-terrain/tests/mutants.py"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CRATE = Path(__file__).resolve().parents[1]
MUTANTS = [
    ("coder.rs", "self.fast >> 4", "self.fast >> 5"),
    ("coder.rs", "self.cache.wrapping_add(carry)", "self.cache"),
    ("coder.rs", "0xFF_u8.wrapping_add(carry)", "0xFF_u8"),
    ("coder.rs", "&& self.data.last() != Some(&0)", ""),
    ("coder.rs", "self.data.len() <= self.at", "true"),
    ("code.rs", "(s[at] - guess + step / 2)", "(s[at] - guess)"),
    ("code.rs", "size += self.long(want.saturating_sub(size))?;", ""),
    ("code.rs", "- near(-3) - near(3) + 8", "- near(-3) - near(3) + 7"),
    ("code.rs", "9 * (b + c)", "8 * (b + c)"),
    ("code.rs", "if v.abs() > i64::from(MAX_HEIGHT)", "if false"),
    ("code.rs", "Edge::Locked => Edge::Locked", "Edge::Locked => Edge::Step(self.step)"),
    ("code.rs", "(self.height(p.0, p.1) + self.height(q.0, q.1) + 1) >> 1", "self.height(p.0, p.1)"),
    ("code.rs", "if head.restate {", "if false {"),
    ("code.rs", "b[0] != VERSION ||", ""),
    ("code.rs", "|| self.k > MAX_K", ""),
    ("code.rs", "Some(b) if head.child && b.len() == side * side", "Some(b) if head.child"),
    ("set.rs", "plan.tolerance) *", "plan.tolerance) * 2 *"),
    ("code.rs", "if was_finer { 1 }", "if was_finer { 2 }"),
    ("code.rs", "Edge::Step(self.at(step, s).0)", "Edge::Step(step)"),
    ("set.rs", "plan.step >> above", "plan.step"),
    ("set.rs", "if there && !here.contains(&(x, y))", "if false"),
    ("set.rs", "low * b;\n                    *post", "low * a;\n                    *post"),
    ("set.rs", "if !tiles.contains_key(&(0, x, y))", "if false"),
    ("lib.rs", "(y * half + r)", "(r)"),
]


def run(job):
    i, (name, old, new), folder = job
    crate = Path(folder) / str(i)
    shutil.copytree(CRATE, crate)
    (crate / "Cargo.toml").write_text(
        '[package]\nname = "o3e-terrain"\nversion = "0.1.0"\nedition = "2021"\n[lib]\nname = "o3e_terrain"\n'
        '[profile.dev]\nopt-level = 2\noverflow-checks = true\n[workspace]\n')
    path = crate / "src" / name
    text = path.read_text()
    if text.count(old) < 1:
        return f"{name}: '{old}' is not in the source"
    path.write_text(text.replace(old, new, 1))
    build = subprocess.run(["cargo", "test", "--offline", "-q", "--no-run"], cwd=crate, capture_output=True, text=True)
    if build.returncode:
        return f"{name}: '{old}' does not compile"
    try:
        test = subprocess.run(["cargo", "test", "--offline", "-q"], cwd=crate, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return None
    return None if test.returncode else f"{name}: '{old}' -> '{new}' survived"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="o3e-terrain.") as folder, ThreadPoolExecutor(3) as pool:
        if (clean := run((-1, ("lib.rs", "x > 1", "x > 1"), folder))) is None or "survived" not in clean:
            sys.exit(f"the unchanged crate must pass first: {clean}")
        bad = [r for r in pool.map(run, ((i, m, folder) for i, m in enumerate(MUTANTS))) if r]
    print("\n".join(bad) or f"{len(MUTANTS)} wrong versions, all caught")
    sys.exit(bool(bad))
