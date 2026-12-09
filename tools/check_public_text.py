"""Pre-commit guard for the public repository: refuse street addresses and personal-looking details.

Usage: python3 tools/check_public_text.py FILE...   (exit 1 and a list if anything matches)
Flags: a house number followed by a street word, "block-lot" pairs, e-mail
addresses and /home/<user> paths. Street NAMES alone are fine. Data files and tests that need such strings must not
be committed.
"""
import re
import sys

STREET = r"(?:Ave(?:nue)?|St(?:reet)?|Rd|Road|Blvd|Boulevard|Dr(?:ive)?|Ln|Lane|Pl(?:ace)?|Ct|Court|Pkwy|Hwy)\b"
PATTERNS = [
    ("house number + street", re.compile(r"\b\d{1,5}\s+(?:[NSEW]\.?\s+|(?:North|South|East|West)\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+" + STREET)),
    ("house number + Broadway/Thames/Ann", re.compile(r"\b\d{3,5}\s+(?:S\.?\s+|South\s+)?(?:Broadway|Thames|Ann)\b", re.I)),
    ("block-lot", re.compile(r"\bblock[- ]lot\b", re.I)),
    ("e-mail", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("home path", re.compile(r"/home/(?!<)[a-z][\w-]+/")),
]
ALLOW = re.compile(r"noreply@anthropic\.com|@types/|\d+\s+(?:m|km|mm|cm|storey|storeys|bays|steps)\b", re.I)


def main(paths):
    bad = 0
    for p in paths:
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for name, rx in PATTERNS:
                m = rx.search(line)
                if m and not ALLOW.search(m.group(0)):
                    print(f"{p}:{n}: {name}: {m.group(0)!r}")
                    bad = 1
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
