"""DEDUCED — browser reader paths must carry their own arm, independent of defaults."""
import re
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).parent
# Scan path literals, including JS templates and relative paths. Ignore file-system
# references and bare byte strings used by HTTP protocol tests.
PAGE = re.compile(
    r"""(?:(?:\b(?:goto|navigate|urlopen)\(\s*|\burl\s*[:=]\s*)['"`]/?(?:index|reader)\.html"""
    r"""|(?<![bB].)(?<=['"`])/(?:index|reader)\.html(?=['"`?#])"""
    r"""|https?://[^/\s'"`]+/(?:index|reader)\.html|(?:index|reader)\.html(?=\?)"""
    r"""|https?://[^/\s'"`]+/(?=\?(?:fly|area|fix|core|bake|warmup)=))"""
    r"""(?:\?([^\s'"`#]*))?"""
)


def problems(source):
    for match in PAGE.finditer(source):
        params = parse_qs((match[1] or "").split("${", 1)[0], keep_blank_values=True)
        for key in ("core", "bake", "warmup", "fix"):
            values = params.get(key, [])
            if len(values) != 1 or (key != "fix" and values[0] not in ("0", "1")):
                yield source.count("\n", 0, match.start()) + 1, key


def test_reader_urls():
    failures = []
    for path in ROOT.rglob("*"):
        if path.suffix in {".py", ".js", ".mjs", ".cjs", ".html", ".ts"} and path != Path(__file__):
            failures.extend((str(path.relative_to(ROOT)), line, key)
                            for line, key in problems(path.read_text()))
    assert not failures, failures


def test_removed_flag():
    source = (ROOT / "browser/r0_fly_drive.mjs").read_text()
    for flag in ("core", "bake", "warmup", "fix"):
        mutant = re.sub(rf"{flag}=[^&]*&", "", source, count=1)
        assert mutant != source
        assert [key for _, key in problems(mutant)] == [flag]
