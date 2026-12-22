"""One rubric for every arm and the baseline (Nick, 22 Dec 2026: writers,
keys, arms and readers all use the same rubric version; the research log of
17 Dec decided v0.2 from the pilot). No API call: Arm A runs with a fake client.
"""
import hashlib
import json

from src.arms import arm_a
from src.baseline import run as baseline

from tests.test_arm_a_log import fake_client, fake_message

AGREED = "rubric_v0.2.md"


def _heading_version(path):
    """'# Rubric v0.2' -> 'rubric@v0.2', read from the file itself."""
    first = path.read_text(encoding="utf-8").splitlines()[0]
    return "rubric@" + first.split()[-1]


def test_arm_a_and_baseline_read_the_agreed_rubric():
    assert arm_a.RUBRIC_FILE.name == AGREED
    assert baseline.RUBRIC_FILE == arm_a.RUBRIC_FILE


def test_version_label_matches_the_file_heading():
    # The label recorded in every log must be the version written in the file read.
    for module in (arm_a, baseline):
        assert module.RUBRIC_VERSION == _heading_version(module.RUBRIC_FILE)
        assert module.RUBRIC_VERSION == "rubric@v0.2"


def test_arm_a_log_records_the_agreed_rubric(tmp_path, monkeypatch):
    monkeypatch.setattr(arm_a, "RUNS_DIR", tmp_path)
    monkeypatch.setattr(arm_a, "load_bundle", lambda site: ("{}", b"png", "0" * 64))
    rec = json.loads(arm_a.run_site(fake_client(fake_message()), "demo-01").read_text(encoding="utf-8"))
    agreed = arm_a.REPO / "prompts" / AGREED
    assert rec["rubric"] == {"version": "rubric@v0.2", "sha256": hashlib.sha256(agreed.read_bytes()).hexdigest()}
