"""Check a generated site: build it, capture it, compare.

    python -m src.generator.check data/synthetic/specs/dev-01.json

1. Build the site from the spec into a temporary folder.
2. Capture it with the usual harness (same stubs, same rules).
3. Compare its facts (banner controls; cookie names and third-party hosts per
   state) with the expected file, as the regression test does.
4. If a hand-built site with the same id exists, also compare the evidence the
   bundle uses: notice blocks (so the same S-numbers), banner text, cookies
   with their lifetimes in days, and requests (host, path, kind, before or
   after the click) per state.

Nothing is written outside the temporary folder.
"""
import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from src.capture.capture import EXPECTED_DIR, SYNTHETIC, capture_site, facts_of
from src.capture.compare import differences
from src.generator.build import build
from src.generator.spec import load


def _requests(record: dict) -> dict:
    return {
        s["state"]: Counter((r["host"], r["path"], r["resource_type"], r["phase"]) for r in s["requests"])
        for s in record["states"]
    }


def _cookies(record: dict) -> dict:
    # Lifetimes in whole days: the bundle shows them, and a fraction of a day
    # only reflects how long the capture took. None = ends with the session.
    return {
        s["state"]: sorted((c["name"], None if c["expires_in_days"] is None else round(c["expires_in_days"]))
                           for c in s["cookies"])
        for s in record["states"]
    }


def evidence_differences(handbuilt: dict, generated: dict) -> list[str]:
    """Where the generated capture's evidence differs from the hand-built one."""
    lines = []
    want_c, got_c = _cookies(handbuilt), _cookies(generated)
    for state in want_c:
        if want_c[state] != got_c.get(state):
            lines.append(f"{state} cookies (name, days): hand-built {want_c[state]} vs generated {got_c.get(state)}")
    if handbuilt["notice"]["blocks"] != generated["notice"]["blocks"]:
        a, b = handbuilt["notice"]["blocks"], generated["notice"]["blocks"]
        first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        lines.append(f"notice differs from block {first}: hand-built {a[first:first + 1]} vs generated {b[first:first + 1]}"
                     f" ({len(a)} vs {len(b)} blocks)")
    if handbuilt["banner"].get("text") != generated["banner"].get("text"):
        lines.append(f"banner text: hand-built {handbuilt['banner'].get('text')!r} vs generated {generated['banner'].get('text')!r}")
    want, got = _requests(handbuilt), _requests(generated)
    for state in want:
        if want[state] != got.get(state, Counter()):
            missing = sorted((want[state] - got.get(state, Counter())).elements())
            extra = sorted((got.get(state, Counter()) - want[state]).elements())
            lines.append(f"{state} requests: missing {missing}; extra {extra}")
    return lines


def check(spec_path: Path, expected_file: Path | None = None) -> list[str]:
    """All differences found; an empty list means the generated site matches."""
    spec = load(spec_path)
    expected_file = expected_file or EXPECTED_DIR / f"{spec.site_id}.json"
    with tempfile.TemporaryDirectory() as tmp:
        site_dir, clickpath_file = build(spec, Path(tmp) / spec.site_id)
        generated = capture_site(spec.site_id, site_dir, clickpath_file)

    problems = [f"capture invalid: {p}" for p in generated["problems"]]
    if expected_file.is_file():
        expected = json.loads(expected_file.read_text(encoding="utf-8"))
        problems += differences(expected, facts_of(generated))
    else:
        problems.append(f"no expected file at {expected_file}")
    if (SYNTHETIC / "sites" / spec.site_id).is_dir():
        problems += evidence_differences(capture_site(spec.site_id), generated)
    return problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build, capture and compare a generated site.")
    parser.add_argument("spec", type=Path)
    parser.add_argument("--expected", type=Path, help="expected file (default data/synthetic/expected/<site_id>.json)")
    args = parser.parse_args()
    found = check(args.spec, args.expected)
    print("MATCH" if not found else "DIFFERS:\n  " + "\n  ".join(found))
    sys.exit(1 if found else 0)
