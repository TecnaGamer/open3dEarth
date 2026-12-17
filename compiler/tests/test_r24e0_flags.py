"""DEDUCED — browser reader paths must carry their own arm, independent of defaults."""
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).parent
TOOLS = ROOT.parents[1] / "research/places/r2/tools"
# Scan path literals, including JS templates and relative paths. Ignore file-system
# references and bare byte strings used by HTTP protocol tests.
PAGE = re.compile(
    r"""(?:(?:\b(?:goto|navigate|urlopen)\(\s*|\burl\s*[:=]\s*)['"`]/?(?:index|reader|observed|pixel)\.html"""
    r"""|(?<![bB].)(?<=['"`])/(?:index|reader|observed|pixel)\.html(?=['"`?#])"""
    r"""|https?://[^/\s'"`]+/(?:index|reader|observed|pixel)\.html|(?:index|reader|observed|pixel)\.html(?=\?)"""
    r"""|https?://[^/\s'"`]+/(?=\?(?:fly|area|fix|core|bake|warmup)=))"""
    r"""(?:\?([^\s'"`#]*))?"""
)


# Bare query literals in simulations and navigation calls have no HTML path.
QUERY = re.compile(
    r"""(?:['"`]\?|(?:\b(?:pair|open)\(\s*|\b(?:q|qOracle|search|query)\s*[:=]\s*)['"`])"""
    r"""((?:area|fly|fix|ring|prof|sms|speed|sse|budget|core|bake|warmup)=[^\s'"`#]+)"""
)


def problems(source):
    # The suite navigation template takes a fully formed plan query.
    source = source.replace("'index.html?'+e.q", "e.page+'?'+e.q")
    for match in QUERY.finditer(source):
        # Concatenated campaign prefixes are checked after expansion below.
        if match[1].endswith("=") or source.startswith("+flags(", match.end()+1):
            continue
        params = parse_qs(match[1], keep_blank_values=True)
        for key in ("core", "bake"):
            if key not in params:
                yield source.count("\n", 0, match.start()) + 1, key
    for match in PAGE.finditer(source):
        params = parse_qs((match[1] or "").split("${", 1)[0], keep_blank_values=True)
        for key in ("core", "bake", "warmup", "fix"):
            values = params.get(key, [])
            if len(values) != 1 or (key != "fix" and values[0] not in ("0", "1")):
                yield source.count("\n", 0, match.start()) + 1, key


def test_reader_urls():
    failures = []
    for base in (ROOT, TOOLS):
        for path in base.rglob("*"):
            if path.suffix in {".py", ".js", ".mjs", ".cjs", ".html", ".ts", ".sh"} and path != Path(__file__):
                failures.extend((str(path.relative_to(base)), line, key)
                                for line, key in problems(path.read_text()))
    assert not failures, failures


def test_removed_flag():
    source = (ROOT / "browser/r0_fly_drive.mjs").read_text()
    for flag in ("core", "bake", "warmup", "fix"):
        mutant = re.sub(rf"{flag}=[^&]*&", "", source, count=1)
        assert mutant != source
        assert [key for _, key in problems(mutant)] == [flag]


def test_missing_arms():
    for url in ("index.html?fly=street", "/reader.html?area=test", "pixel.html?fix=10",
                "?fly=street", "observed.html?prof=1", "https://fixture/?fly=street"):
        assert {"core", "bake"} <= {key for _, key in problems(repr(url))}


def test_plan_queries():
    subprocess.run(["node", "--input-type=module", "-e", """
import assert from 'node:assert/strict';
import {plan} from './analyse_r24pre.mjs';
import {plan as d} from './analyse_r24d.mjs';
import {plan as d2} from './analyse_r24d2.mjs';
for(const {q} of [...plan('A'),...plan('B'),...d(),...d2()]){
  const flags=new URLSearchParams(q);
  for(const k of ['core','bake'])assert.match(flags.getAll(k).join(),/^[01]$/,q);
}
"""], cwd=TOOLS, check=True)


def test_reader_switches():
    source = (ROOT.parent / "web/static/reader.js").read_text()
    assert not re.search(r"""Q\.(?:has|get)\(['"]core['"]|CORE_REQUESTED|coreFallback""", source)
    for setting in ("BAKE=Q.get('bake')!=='0'", "WARMUP=Q.get('warmup')==='1'"):
        assert source.count(setting) == 1
