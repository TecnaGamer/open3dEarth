"""Preflight for offline reader builds. Scan Rust tokens without inspecting types."""
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "native/o3e-reader/src"
BANNED = set("""
mul_add powi powf pow sin cos tan asin acos atan atan2 hypot sqrt cbrt exp ln log to_radians to_degrees
max min round signum clamp rem_euclid libm sort_unstable sort_unstable_by sort_unstable_by_key
total_cmp HashMap HashSet BTreeMap BTreeSet
""".split())
INT = re.compile("[iu](8|16|32|64|128|size)")
TOKEN = re.compile(r'//[^\n]*|/\*|(?:br|cr|r)(#*)"|(?:b|c)?"(?:\\.|[^"\\])*"|'
                   r"b?'(?:\\.|[^'\\])'|(?:r#)?\w+|::|\S", re.S)
ALLOW = set((HERE / "r25_lint_allow.txt").read_text().splitlines())


def tokens(text):
    pos = 0
    while match := TOKEN.search(text, pos):
        word, pos = match[0], match.end()
        if word == "/*":
            depth = 1
            while depth:
                delim = re.compile(r"/\*|\*/").search(text, pos)
                if not delim:
                    raise ValueError("unterminated Rust comment")
                depth += 1 if delim[0] == "/*" else -1
                pos = delim.end()
        elif match[1] is not None:
            end = '"' + match[1]
            pos = text.index(end, pos) + len(end)
        elif not word.startswith("//") and '"' not in word and not word.endswith("'"):
            yield word.removeprefix("r#"), match.start()


def findings(path, text):
    stack, prev, last, fn = [], "", "", ""
    for word, pos in tokens(text):
        if last == "fn":
            fn = word
        if word == "{":
            stack.append(fn)
            fn = ""
        elif word == "}" and stack:
            stack.pop()
        elif word == ";":
            fn = ""
        if (word in BANNED or (word == "f32" and path != "facade/meshes.rs")
                or (last == "as" and INT.fullmatch(word))):
            scope = fn or next((s for s in reversed(stack) if s), "")
            if (prev, last) != ("fmath", "::") and f"{path}:{scope}" not in ALLOW:
                yield text.count("\n", 0, pos) + 1, word
        prev, last = last, word


def preflight(crate):
    if any(k in {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"} or
           re.fullmatch("CARGO_TARGET_.+_RUSTFLAGS", k) for k in os.environ):
        raise RuntimeError("reader build requires default Rust flags")
    crate = Path(crate).resolve()
    dirs = [p / ".cargo" for p in (crate, *crate.parents)]
    dirs.append(Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo")))
    for d in dirs:
        for config in (d / "config.toml", d / "config"):
            if config.is_file() and b"rustflags" in config.read_bytes():
                raise RuntimeError("reader build refuses configured rustflags")
    for p in [SRC/"tables.rs", SRC/"value.rs", *(SRC/"facade").rglob("*.rs")]:
        for line, word in findings(p.relative_to(SRC).as_posix(), p.read_text()):
            raise RuntimeError(f"{p.name}:{line} forbidden reader token {word}")


def test_preflight():
    fixture = (HERE / "r25_lint_fixture.rs").read_text()
    found = list(findings("probe.rs", fixture))
    assert {line for line, _ in found} == set(range(1, len(fixture.splitlines())+1))
    assert BANNED <= {word for _, word in found}
    assert not list(findings("probe.rs", 'fmath::sin(x); /* a /* max */ sin */ r#"min"#; "a sin"'))
    preflight(SRC.parents[1])
    return len(found)


if __name__ == "__main__":
    print("LOCAL-MEASURED preflight PASS, fixture violations", test_preflight())
