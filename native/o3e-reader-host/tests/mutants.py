"""M-EXEC. Isolate each source change from the checkout. Compile errors never count."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

native = Path(__file__).resolve().parents[2]
test = Path(__file__).with_name("faults.py")
# Explicit --target puts mutated artifacts under target/<triple>/, separate
# from the checkout's release/ even after an interrupted mutant build.
version = subprocess.check_output(["rustc", "-vV"], text=True)
triple = next(line.split()[1] for line in version.splitlines() if line.startswith("host:"))
host = Path(os.environ["CARGO_TARGET_DIR"]) / triple / "release/o3e-reader-host"
site = Path(sys.argv[1]).resolve()
main = "o3e-reader-host/src/main.rs"
library = "o3e-reader-host/src/lib.rs"
store = "o3e-reader-host/src/store.rs"
frame = "o3e-reader-host/src/frame.rs"
buildings = "o3e-reader-host/src/buildings.rs"
index = "o3e-reader-host/src/site.rs"
tile = "o3e-reader/src/tile.rs"
cases = [
    ("manifest", index, "hex(&canonical::digest(&index)?) != pin_sha", "false", "bbox"),
    ("key", tile, "(c.level, c.x, c.y) != (level, x, y)", "false", "swap"),
    ("first-only", tile, "if let Some((x, y)) = xy {",
     "if let Some((x, y)) = xy.filter(|_| c.offset == obj.chunks[0].offset) {", "last-y"),
    ("ancillary", tile, "if let Some((x, y)) = xy {",
     'if let Some((x, y)) = xy.filter(|_| &c.tag != b"IDS ") {', "ids-only"),
    ("stored", library, "hex(&sha256(&data)) != sha", "false", "stored"),
    ("tail", library, "remaining != 0 || ", "", "trailing"),
    ("stale", index, "|s| s != pin_sha", "|_| false", "stale"),
    ("reflection", index, "det <= 0.", "false", "reflection"),
    ("root", main, "&object.root", "&bytes[32..64].try_into().unwrap()", "forged-root"),
]
# Rows for the library. The witness is a Rust test, on the sites named by
# O3E_SYNTHETIC (check.sh makes them).
exact = "full_buildings_equal_the_truth"
owner = "every_roof_has_one_owner"
library_cases = [
    ("link", library, "fs::symlink_metadata(&path)?.is_symlink()", "false", "objects_are_checked_at_every_read"),
    ("object", library, "hex(&sha256(&data)) != sha", "false", "objects_are_checked_at_every_read"),
    ("cell-root", store, "container::read(&bytes, &cell.root)?",
     "container::read(&bytes, &bytes[32..64].try_into().unwrap())?", "objects_are_checked_at_every_read"),
    ("frame", frame, 'format!("sha256:{}", hex(&sha256(record))) != digest', "false", "one_changed_byte_is_refused"),
    ("materials", index, "sha256(&data) != expected", "false", "one_changed_byte_is_refused"),
    ("basis", frame, "(a - b).abs() > 1e-9", "false", "refuses_other_bytes_and_other_axes"),
    ("ring", buildings, "worst = worst.max(d);", "", "rings_close_over_the_grid"),
    ("floor", buildings, "[true, false, true] => [*r, *p],", "[true, _, true] => [*r, *p],", "rings_ignore_winding"),
    ("north", buildings, "y * scale + north", "north - y * scale", exact),
    ("origin", buildings, "x * scale + east", "x * scale", exact),
    ("roof-frame", buildings, "|[x, y, z]| [x * scale + east, y * scale + north, z * scale]",
     "|[x, y, z]| place(&cell.frame, [x * scale + east, y * scale + north, z * scale])", exact),
    ("axes", buildings, "[row(0), -row(2), row(1)]", "[row(0), row(2), row(1)]", exact),
    ("neighbours", buildings, "i.abs_diff(x) <= 1 && j.abs_diff(y) <= 1", "(i, j) == (x, y)", owner),
    ("ring-cells", buildings, "let near = around(site, &batch.cells);", "let near = batch.cells.clone();", "one_call_or_many"),
    ("coloured", buildings, ' || name.starts_with("rc_")', "", owner),
    ("step-in", buildings, "STEP_IN_M: f64 = 0.05", "STEP_IN_M: f64 = 0.", "flush_sides_belong"),
    ("stored-size", library, "data.len() != bytes", "false", "objects_are_checked_at_every_read"),
    ("raw-limit", store, " || cell.raw > MAX_RAW", "", "objects_are_checked_at_every_read"),
    ("inner-outline", buildings, "size.then_with(|| new.0.cmp(&b.0)).is_lt()", "new.0.cmp(&b.0).is_lt()",
     "a_house_in_the_outline_of_another_keeps_its_roof"),
    ("same-outline", buildings, "size.then_with(|| new.0.cmp(&b.0)).is_lt()", "size.is_lt()",
     "a_house_in_the_outline_of_another_keeps_its_roof"),
    ("decks", buildings, "flat >= MOST * all", "false", "the_shape_of_a_roof"),
    ("winding", buildings, "if *z < 0. { (-x, -y) } else { (*x, *y) }", "{ let _ = z; (*x, *y) }", "the_shape_of_a_roof"),
    ("equal-slopes", buildings, "1.001 * best[0]", "best[0]", "the_shape_of_a_roof"),
    ("bad-record", buildings, "Err(e) if !e.transient() => blank", "Err(e) if !e.transient() && false => blank",
     "one_bad_record_costs_one_building"),
    ("close-work", buildings, "*left = left.checked_sub(ends.len() * ends.len())?;", "", "outlines_that_are_too_much_work"),
    ("owner-work", buildings, "left = left.checked_sub(new.1.edges.len())?;", "", "roofs_that_are_too_much_work"),
    ("wall-work", buildings, "left.checked_sub(work)", "left.checked_sub(work * 0)", "walls_that_are_too_much_work"),
    ("kept", buildings, 'left.checked_sub(kept).ok_or(Unsupported("memory"))?', "left.saturating_sub(kept)",
     "one_call_keeps_only_so_much"),
    ("print", "o3e-reader-host/src/bin/audit.rs", "out.buildings += 1;",
     'out.buildings += 1; println!("{:?}", b.id);', "audit_prints_counts_only"),
]


def build(cwd):
    subprocess.run(["cargo", "build", "--offline", "--locked", "--release", "-j1",
                    "--target", triple, "-p", "o3e-reader-host"], cwd=cwd, check=True)


def cargo_test(name):
    return subprocess.run(["cargo", "test", "--offline", "--locked", "--release", "-j1", "--target", triple,
                           "-p", "o3e-reader-host", name], cwd=copy, text=True, capture_output=True)


def run():
    return subprocess.run([sys.executable, "-I", test, host, site], text=True, capture_output=True)


with TemporaryDirectory() as scratch:
    copy = Path(scratch) / "native"
    vectors = "compiler/tests/manifest_vectors.json"          # a unit test includes it
    (Path(scratch) / vectors).parent.mkdir(parents=True)
    shutil.copyfile(native.parent / vectors, Path(scratch) / vectors)
    for package in ("o3e-reader", "o3e-reader-host", "o3e-core"):
        shutil.copytree(native / package, copy / package, copy_function=shutil.copyfile)
    for file in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(native / file, copy / file)
    build(copy)
    control = run()
    assert control.returncode == 0, control.stderr
    failed = []
    for name, relative, before, after, witness in cases:
        path = copy / relative
        original = path.read_text()
        assert original.count(before) == 1, name
        path.write_text(original.replace(before, after))
        build(copy)
        result = run()
        path.write_text(original)
        if not result.returncode:
            print(name, "SURVIVED", flush=True)
            failed.append(name)
        else:
            message = result.stderr.splitlines()[-1]
            assert message.startswith(f"AssertionError: {witness} expected ") and message.rstrip().endswith("got 0"), result.stderr
            print(name, "KILLED", message.removeprefix("AssertionError: ").strip(), flush=True)
    build(copy)
    control = run()
    assert control.returncode == 0, control.stderr
    control = cargo_test("")
    assert control.returncode == 0 and "SKIPPED" not in control.stderr, control.stdout + control.stderr
    for name, relative, before, after, witness in library_cases:
        path = copy / relative
        original = path.read_text()
        assert original.count(before) == 1, name
        path.write_text(original.replace(before, after))
        result = cargo_test(witness)
        path.write_text(original)
        assert "could not compile" not in result.stderr, result.stderr
        if not result.returncode:
            print(name, "SURVIVED", flush=True)
            failed.append(name)
        else:
            assert witness in result.stdout and "FAILED" in result.stdout, result.stdout
            print(name, "KILLED", witness, flush=True)
    cases += library_cases
    print("clean PASS", len(cases)-len(failed), "killed", len(failed), "survived")
    assert not failed
