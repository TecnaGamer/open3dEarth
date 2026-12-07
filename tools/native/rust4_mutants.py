"""RUST-4 mutation check of the direct native gate: each mutant is ONE deliberate source defect in validate.rs / gate.rs,
built into a private copy of native/ and run against compiler/tests/test_rust4.py (DirectParity: fixtures, random scenes,
adversarial inputs, exact reporting path). A mutant must make the suite FAIL (detected); a surviving mutant is either
an equivalent mutant (argued in the output) or a gap in the corpus.
usage: python -I -B tools/native/rust4_mutants.py --work <empty dir> [--only name ...] [--out results.json]
Builds with `cargo build --release --locked --offline -j 2 --lib` (nice 19 by the caller); never touches native/ itself.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable

# (name, file, old, new, note). `old` must occur exactly once.
MUTANTS = [
    # EQUIVALENT by construction: a flat triangle has N_h != 0, so `_ccw` never drops an F x F pair and the explicit
    # key creation is always followed by per-row additions (kept to mirror the reference literally)
    ("orient_key_presence", "validate.rs", 'if !pairs.is_empty() {\n        stats.add("orient_fallbacks", 0);\n    }', "", ""),
    ("height_counts_one_side", "gate.rs", "out.height_unc = u1 as u8 + u2 as u8;", "out.height_unc = u1 as u8;", ""),
    ("v_to_mm_round_half_away", "validate.rs", "Ok(x.round_ties_even() as i64)", "Ok(x.round() as i64)",
     "differs only on exact .5 mm ties: may be equivalent on the corpus"),
    ("abs_rule_ignores_hi", "validate.rs", "if ah < al { ah } else { al }", "al", ""),
    ("quotient_ties_toward_zero", "validate.rs", "(sticky || m & 1 == 1)", "sticky",
     "only exact binary ties of the exact quotient: may be equivalent on the corpus"),
    ("degenerate_message", "validate.rs", "exactly degenerate triangle(s)", "exactly degenerate triangles", ""),
    ("flat_strict", "validate.rs", "r.iter().map(|x| x.0 >= 0).collect()", "r.iter().map(|x| x.0 > 0).collect()",
     "differs only on exactly-60-degree triangles"),
    ("tilt_one_condition", "validate.rs", "if sg[0] > 0 && sg[1] > 0 {", "if sg[0] > 0 {", ""),
    ("facing_swapped", "validate.rs", "if o.dot > 0 { &mut steep_conf } else { &mut b2b }",
     "if o.dot < 0 { &mut steep_conf } else { &mut b2b }", ""),
    ("axis_swapped", "validate.rs", "let perm = if axis_x { [1, 2, 0] } else { [2, 0, 1] };",
     "let perm = if axis_x { [2, 0, 1] } else { [1, 2, 0] };", ""),
    ("clearance_non_strict", "validate.rs", "if (0..15).any(|r| valid[r] && sg[r] < 0) {",
     "if (0..15).any(|r| valid[r] && sg[r] <= 0) {", ""),
    ("collapsed_rule_inverted", "validate.rs", '|| (v == "up") != over_is_a {', '|| (v == "up") == over_is_a {', ""),
    ("unstable_owner_sort", "validate.rs", "order.sort_by(|&i, &j|", "order.sort_unstable_by(|&i, &j|",
     "differs only when duplicate owners reorder (may be equivalent for small inputs)"),
    ("idx_of_first_wins", "validate.rs", "idx_of.insert(nm, i); // last index wins (dict comprehension)",
     "idx_of.entry(nm).or_insert(i);", ""),
    ("report_exact_ignored", "validate.rs", "    if o.report_exact {\n        cnt.report_exact_rows += 1;",
     "    if false {\n        cnt.report_exact_rows += 1;", ""),
    ("escape_backspace_as_u", "validate.rs", "'\\u{8}' => out.extend_from_slice(b\"\\\\b\"),", "", ""),
    ("tilt_counts_x_only", "validate.rs", "        (Some(a), Some(b)) => ([a, b], false),\n        _ => (pr::expr_tilt",
     "        (Some(a), _) => ([a, b_sign(t, d, rn, p1, p2)], false),\n        _ => (pr::expr_tilt", "build helper"),
    ("dup_threshold", "validate.rs", "filter(|(_, &n)| n > 1)", "filter(|(_, &n)| n >= 1)", ""),
    ("steep_ccw_not_counted", "validate.rs", "o.ccw_unc = ua as u8 + ub as u8;", "o.ccw_unc = 0; let _ = (ua, ub);", ""),
    ("class_ccw_not_counted", "validate.rs",
     'stats.add("class_fallbacks", r.iter().filter(|x| x.2).count() as u64);', "", ""),
    ("b2b_policy_ignored", "validate.rs", "    if pol.b2b_error {\n", "    if false {\n", ""),
    ("pair_steep_order", "validate.rs", "let (g, unc) = steep_signs(a0, b0, na, da);",
     "let (g, unc) = steep_signs(b0, a0, na, da);", "symmetric predicate: expected EQUIVALENT"),
    ("orient_key_presence_note", "validate.rs", "stats.add(\"orient_fallbacks\", o.orient_unc as u64);\n            if o.cls == 0 {",
     "stats.add(\"orient_fallbacks\", o.orient_unc as u64 + (o.cls == 0) as u64);\n            if o.cls == 0 {",
     "control: a counting change on the F x F path must be detected"),
]
_HELPER = '''
fn b_sign(t: &Tri, d: i64, rn: i64, p1: i64, p2: i64) -> i8 {
    pr::expr_tilt_exclusion(t, d, rn, p1, p2)[1].sign()
}
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args()
    work = Path(a.work)
    res = []
    for name, fname, old, new, note in MUTANTS:
        if a.only and name not in a.only:
            continue
        src = work / name / "native"
        if src.parent.exists():
            shutil.rmtree(src.parent)
        shutil.copytree(REPO / "native", src, ignore=shutil.ignore_patterns("target"))
        f = src / "o3e-core" / "src" / fname
        text = f.read_text()
        if text.count(old) != 1:
            res.append({"mutant": name, "result": "NOT_APPLIED", "count": text.count(old)})
            print(json.dumps(res[-1]), flush=True)
            continue
        text = text.replace(old, new)
        if name == "tilt_counts_x_only":
            text += _HELPER
        f.write_text(text)
        tgt = work / "target"
        t0 = time.perf_counter()
        b = subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "2", "--lib",
                            "--target-dir", str(tgt)], cwd=src, capture_output=True, text=True)
        if b.returncode != 0:
            res.append({"mutant": name, "result": "BUILD_FAILED", "stderr": b.stderr[-800:]})
            print(json.dumps(res[-1]), flush=True)
            continue
        lib = work / name / "libo3e_core.so"
        shutil.copyfile(tgt / "release" / "libo3e_core.so", lib)
        env = dict(os.environ, O3E_NATIVE_LIB=str(lib), O3E_REQUIRE_NATIVE="1")
        r = subprocess.run([PY, "-I", "-B", "-m", "unittest", "discover", "-s", "compiler/tests", "-t", ".", "-p",
                            "test_rust4.py", "-k", "DirectParity", "-k", "Admission"], cwd=REPO, env=env, capture_output=True, text=True,
                           timeout=1200)
        failed = [ln.split("(")[0].split(":", 1)[1].strip() for ln in r.stderr.splitlines()
                  if ln.startswith(("FAIL:", "ERROR:"))]
        ran = next((int(ln.split()[1]) for ln in r.stderr.splitlines() if ln.startswith("Ran ")), 0)
        # a failure only counts as a detection if the suite actually ran (an import/collection error is INVALID)
        result = "SURVIVED" if r.returncode == 0 else ("DETECTED" if ran >= 5 and failed and
                                                       not any("_FailedTest" in ln for ln in r.stderr.splitlines())
                                                       else "INVALID_RUN")
        if result == "SURVIVED":                          # second net: the crate's own unit tests on the mutant
            ct = subprocess.run(["cargo", "test", "--release", "--locked", "--offline", "-j", "2", "--lib",
                                 "--target-dir", str(tgt)], cwd=src, capture_output=True, text=True)
            if ct.returncode != 0:
                result = "DETECTED"
                failed = ["cargo test: " + ", ".join(ln.split()[1] for ln in ct.stdout.splitlines()
                                                     if ln.startswith("test ") and ln.endswith("FAILED"))]
        res.append({"mutant": name, "result": result, "failing_tests": failed, "ran": ran, "note": note,
                    "seconds": round(time.perf_counter() - t0, 1),
                    "first_failure": next((ln for ln in r.stderr.splitlines() if ln.startswith("AssertionError")), "")[:300]})
        print(json.dumps(res[-1]), flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
