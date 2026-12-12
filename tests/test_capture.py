"""Regression test for the capture harness.

For every site with a file in data/synthetic/expected/, capture the site again
and check that the capture is valid, that the banner's controls match the
expected file (same type, label and order), and that each state's cookie names
and third-party hosts match exactly. A change to the harness, a stub or a site
that shifts the evidence then shows up here.

Run from the repository root:
    python -m pytest tests/ -v

Refresh a baseline (only after checking the new capture is right):
    python -m src.capture.capture dev-01 --save-expected
"""
import json
from collections import Counter

import pytest

from src.capture.capture import EXPECTED_DIR, facts_of

EXPECTED_FILES = sorted(EXPECTED_DIR.glob("*.json"))


def _missing_extra(want: list, got: list) -> list[str]:
    # Counters, not sets: a cookie name set twice (two domains) must still
    # match exactly.
    want, got = Counter(want), Counter(got)
    parts = []
    if want - got:
        parts.append(f"missing {sorted((want - got).elements())}")
    if got - want:
        parts.append(f"extra {sorted((got - want).elements())}")
    return parts


def differences(expected: dict, actual: dict) -> list[str]:
    """One line per part that differs, naming what is missing (expected but
    not seen) and what is extra (seen but not expected)."""
    lines = []

    want_c, got_c = expected.get("banner_controls", []), actual["banner_controls"]
    if want_c != got_c:
        parts = _missing_extra(want_c, got_c) or [f"same controls, different order: {got_c}"]
        lines.append("banner controls " + "; ".join(parts))

    exp_states, act_states = expected["states"], actual["states"]
    for state in sorted(set(exp_states) | set(act_states)):
        if state not in act_states:
            lines.append(f"{state}: state missing from capture")
            continue
        if state not in exp_states:
            lines.append(f"{state}: state not in expected file")
            continue
        parts = []
        for fact in ("cookies", "hosts"):
            parts += [f"{fact} {p}" for p in _missing_extra(exp_states[state][fact], act_states[state][fact])]
        if parts:
            lines.append(f"{state}: " + "; ".join(parts))
    return lines


@pytest.mark.parametrize("expected_file", EXPECTED_FILES, ids=lambda p: p.stem)
def test_capture_matches_expected(expected_file, captured):
    expected = json.loads(expected_file.read_text(encoding="utf-8"))
    record = captured(expected_file.stem)

    assert record["valid"], "capture is invalid:\n  " + "\n  ".join(record["problems"])

    diff = differences(expected, facts_of(record))
    assert not diff, "capture differs from expected file:\n  " + "\n  ".join(diff)
