"""The scorer's --types option (baseline spec sections 9 and 11).

Made-up keys only (demo-...), as in tests/test_scoring.py. With types given,
only those issue types count: findings, planted issues, borderline cases and
decoys of other types drop out. Without types, nothing changes.
"""
import copy
import json

import pytest

from src.scoring.keys import Key
from src.scoring.score import render, restrict, run, score_log, score_site

SENTENCE = "We may use the information we collect for other purposes that we choose."
SUBSET = ["R4", "R5", "R6"]

KEY = {
    "site_id": "demo-01",
    "key_version": "demo-01@test",
    "written": "2026-12-18",
    "issues": [
        {"id": "P1", "issue_type": "R4", "location": {"kind": "cookie", "name": "_xa"}},
        {"id": "P2", "issue_type": "R2", "location": {"sentence": SENTENCE}},
        {"id": "P3", "issue_type": "R6", "location": "consent_banner"},
    ],
    "decoys": [
        {"id": "D1", "issue_types": ["R4", "R5"], "location": {"kind": "cookie", "name": "sessionid"}},
        {"id": "D2", "issue_types": ["R3"], "location": {"domain": "cdn.example-fonts.com"}},
    ],
    "borderline": [
        {"id": "B1", "issue_type": "R3", "location": {"domain": "widgets.example-chat.io"}, "rule": "R3: two companies fit"},
    ],
}


def key():
    return Key.model_validate(copy.deepcopy(KEY))


def f(issue_type, location):
    return {"issue_type": issue_type, "location": location, "evidence": ["banner"],
            "statement_kind": "observation", "confidence": 0.9, "explanation": "x"}


FINDINGS = [
    f("R4", {"kind": "cookie", "name": "_xa"}),          # hit
    f("R2", {"sentence": "We sell data."}),               # false alarm in the full view
    f("R3", {"domain": "cdn.example-fonts.com"}),         # false alarm on decoy D2 in the full view
    f("R5", {"kind": "cookie", "name": "sessionid"}),     # false alarm on decoy D1 in both views
]


def log(findings, arm="A"):
    return {"arm": arm, "site_id": "demo-01", "outcome": "ok", "findings": findings}


def counts(s):
    return len(s.hits), s.false_alarms, len(s.misses), s.decoys_total, len(s.decoys_flagged)


def test_full_view_is_unchanged_without_types():
    assert counts(score_log(key(), log(FINDINGS))) == counts(score_site(key(), FINDINGS)) == (1, 3, 2, 2, 2)


def test_subset_drops_other_types_everywhere():
    s = score_log(key(), log(FINDINGS), types=SUBSET)
    # R2 finding and R3 finding gone; R2 issue not a miss; decoy D2 (R3 only) gone.
    assert counts(s) == (1, 1, 1, 1, 1)
    assert s.misses == ["P3"]


def test_restrict_narrows_decoy_types_and_borderline():
    k = restrict(key(), ["R5", "R3"])
    assert [i.id for i in k.issues] == []
    assert [(d.id, d.issue_types) for d in k.decoys] == [("D1", ["R5"]), ("D2", ["R3"])]
    assert [b.id for b in k.borderline] == ["B1"]
    assert key().decoys[0].issue_types == ["R4", "R5"]  # the original key is untouched


def test_form_names_the_subset():
    s = score_log(key(), log(FINDINGS), types=SUBSET)
    form = render("A", [s], {"demo-01": key()}, "keys/", [], types=SUBSET)
    assert "types R4, R5, R6 only (subset view)" in form.splitlines()[0]
    assert "subset view" not in render("A", [score_log(key(), log(FINDINGS))], {"demo-01": key()}, "keys/", [])


@pytest.fixture
def folders(tmp_path):
    keys_dir, runs_dir = tmp_path / "keys", tmp_path / "runs"
    keys_dir.mkdir()
    (keys_dir / "demo-01.json").write_text(json.dumps(KEY), encoding="utf-8")
    (runs_dir / "demo-01").mkdir(parents=True)
    (runs_dir / "demo-01" / "2026-12-18T100000Z.json").write_text(json.dumps(log(FINDINGS, "baseline")), encoding="utf-8")
    return keys_dir, runs_dir


def test_run_with_types(folders):
    keys_dir, runs_dir = folders
    scores, _, _ = run(keys_dir, "baseline", runs_dir=runs_dir, types=SUBSET)
    assert counts(scores[0]) == (1, 1, 1, 1, 1)


@pytest.mark.parametrize("types", [None, ["R4", "R2"], ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]])
def test_baseline_only_scored_on_r4_r5_r6(folders, types):
    # Decision 6A: spec 9 says the baseline never gets a seven-type F1.
    keys_dir, runs_dir = folders
    with pytest.raises(SystemExit, match="R4, R5 and R6"):
        run(keys_dir, "baseline", runs_dir=runs_dir, types=types)


def test_unknown_type_is_refused(folders):
    keys_dir, runs_dir = folders
    with pytest.raises(SystemExit, match="R9"):
        run(keys_dir, "A", runs_dir=runs_dir, types=["R4", "R9"])


def test_failed_site_left_out_of_subset_false_signal_rate():
    # Decision Q8 in the subset view: demo-02 failed, so its decoy D1 (D2 is R3,
    # outside the subset) is left out; the failed-runs count is printed too.
    k2 = Key.model_validate(dict(copy.deepcopy(KEY), site_id="demo-02"))
    ok = score_log(key(), log(FINDINGS), types=SUBSET)
    failed = score_log(k2, {"arm": "A", "site_id": "demo-02", "outcome": "schema_failure", "findings": None},
                       types=SUBSET)
    form = render("A", [ok, failed], {"demo-01": key(), "demo-02": k2}, "keys/", [], types=SUBSET)
    assert "types R4, R5, R6 only (subset view)" in form.splitlines()[0]
    rate = next(line for line in form.splitlines() if line.startswith("False-signal rate:"))
    assert rate == "False-signal rate: 1 of 1 decoys flagged = 1.00 (above the 20% limit); failed runs: 1"
