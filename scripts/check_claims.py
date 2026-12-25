#!/usr/bin/env python3
"""Check that every claim in evals/claims.json is still on its PostgreSQL documentation page.

  python3 scripts/check_claims.py --online

Offline, tests/test_docs.py only checks that each claim is still stated in the skill.
"""

import html
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def page_text(url: str) -> str:
    with urllib.request.urlopen(url, timeout=30) as response:
        body = response.read().decode("utf-8", "replace")
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split()).casefold()


def main() -> int:
    if "--online" not in sys.argv:
        print("pass --online to fetch the documentation pages", file=sys.stderr)
        return 2
    claims = json.loads((ROOT / "evals" / "claims.json").read_text(encoding="utf-8"))
    pages: dict[str, str] = {}
    failed = 0
    for claim in claims:
        url = claim["url"]
        if url not in pages:
            pages[url] = page_text(url)
        found = claim["phrase"].casefold() in pages[url]
        failed += not found
        print(f"{'OK  ' if found else 'MISS'} {claim['skill']!r}: {claim['phrase']!r} at {url}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
