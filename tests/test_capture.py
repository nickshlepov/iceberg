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

import pytest

from src.capture.capture import EXPECTED_DIR, facts_of
from src.capture.compare import differences

EXPECTED_FILES = sorted(EXPECTED_DIR.glob("*.json"))


@pytest.mark.parametrize("expected_file", EXPECTED_FILES, ids=lambda p: p.stem)
def test_capture_matches_expected(expected_file, captured):
    expected = json.loads(expected_file.read_text(encoding="utf-8"))
    record = captured(expected_file.stem)

    assert record["valid"], "capture is invalid:\n  " + "\n  ".join(record["problems"])

    diff = differences(expected, facts_of(record))
    assert not diff, "capture differs from expected file:\n  " + "\n  ".join(diff)
