"""Regression test for the capture harness.

For every site with a file in data/synthetic/expected/, capture the site again
and check that the capture is valid and that each state's cookie names and
third-party hosts match the expected file exactly. A change to the harness,
a stub or a site that shifts the evidence then shows up here.

Run from the repository root:
    python -m pytest tests/ -v

Refresh a baseline (only after checking the new capture is right):
    python -m src.capture.capture dev-01 --save-expected
"""
import json
from collections import Counter

import pytest

from src.capture.capture import EXPECTED_DIR, capture_site, facts_of

EXPECTED_FILES = sorted(EXPECTED_DIR.glob("*.json"))


def differences(expected: dict, actual: dict) -> list[str]:
    """One line per state and fact that differs, naming what is missing
    (expected but not seen) and what is extra (seen but not expected)."""
    lines = []
    for state in sorted(set(expected) | set(actual)):
        if state not in actual:
            lines.append(f"{state}: state missing from capture")
            continue
        if state not in expected:
            lines.append(f"{state}: state not in expected file")
            continue
        parts = []
        for fact in ("cookies", "hosts"):
            # Counters, not sets: a cookie name set twice (two domains) must
            # still match exactly.
            want, got = Counter(expected[state][fact]), Counter(actual[state][fact])
            if want - got:
                parts.append(f"{fact} missing {sorted((want - got).elements())}")
            if got - want:
                parts.append(f"{fact} extra {sorted((got - want).elements())}")
        if parts:
            lines.append(f"{state}: " + "; ".join(parts))
    return lines


@pytest.mark.parametrize("expected_file", EXPECTED_FILES, ids=lambda p: p.stem)
def test_capture_matches_expected(expected_file):
    expected = json.loads(expected_file.read_text(encoding="utf-8"))
    record = capture_site(expected_file.stem)

    assert record["valid"], "capture is invalid:\n  " + "\n  ".join(record["problems"])

    diff = differences(expected["states"], facts_of(record))
    assert not diff, "capture differs from expected file:\n  " + "\n  ".join(diff)
