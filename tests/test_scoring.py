"""The scoring script, with made-up keys only.

Every key here describes an invented site (demo-01) with invented names; none
describes a real dev or test site. Each matching test includes a near miss
that must not match, so the rules are seen failing as well as passing.
"""
import copy
import json
from difflib import SequenceMatcher

import pytest

from src.scoring.keys import Key, KeyError_, load_key
from src.scoring.match import normalise_sentence, sentence_similarity, sentences_match, shorten_domain
from src.scoring.score import SiteScore, prf, render, run, score_log, score_site

SENTENCE = "We may use the information we collect for other purposes that we choose."

KEY = {
    "site_id": "demo-01",
    "key_version": "demo-01@test",
    "written": "2026-12-14",
    "issues": [
        {"id": "P1", "issue_type": "R4", "location": {"kind": "cookie", "name": "_xa"},
         "aliases": [{"kind": "cookie", "name": "_xa_*"}, {"kind": "domain", "name": "stats.example-metrics.com"}]},
        {"id": "P2", "issue_type": "R2", "location": {"sentence": SENTENCE}},
        {"id": "P3", "issue_type": "R6", "location": "consent_banner"},
    ],
    "decoys": [
        {"id": "D1", "issue_types": ["R4", "R5"], "location": {"kind": "cookie", "name": "sessionid"}},
        {"id": "D2", "issue_types": ["R3"], "location": {"domain": "cdn.example-fonts.com"}},
    ],
    "borderline": [
        {"id": "B1", "issue_type": "R3", "location": {"domain": "widgets.example-chat.io"},
         "rule": "R3: the description fits two companies"},
    ],
}


def key(edit=None):
    raw = copy.deepcopy(KEY)
    if edit:
        edit(raw)
    return Key.model_validate(raw)


def f(issue_type, location):
    return {"issue_type": issue_type, "location": location, "evidence": ["banner"],
            "statement_kind": "observation", "confidence": 0.9, "explanation": "x"}


def totals(s):
    return len(s.hits), s.false_alarms, len(s.misses)


def test_plan_worked_example():
    """Plan, "Scoring": 3 planted issues, 2 false signals, 4 findings (2
    correct, 1 on a false signal, 1 invented) give TP 2, FP 2, FN 1, precision
    0.50, recall 0.67, F1 0.57, false-signal rate 1 of 2."""
    s = score_site(key(), [
        f("R4", {"kind": "cookie", "name": "_xa"}),
        f("R2", {"sentence": SENTENCE}),
        f("R4", {"kind": "cookie", "name": "sessionid"}),
        f("R1", {"element": "retention"}),
    ])
    assert totals(s) == (2, 2, 1)
    p, r, f1 = prf(*totals(s))
    assert (round(p, 2), round(r, 2), round(f1, 2)) == (0.50, 0.67, 0.57)
    assert s.decoys_flagged == {"D1"} and s.decoys_total == 2


@pytest.mark.parametrize("name, short", [
    ("www.google-analytics.com", "google-analytics.com"),
    ("ssl.google-analytics.com", "google-analytics.com"),
    ("https://stats.example-metrics.com/collect?x=1", "example-metrics.com"),
    ("STATS.Example-Metrics.com.", "example-metrics.com"),
    ("tracker.example.com:8443", "example.com"),
    ("www.shop.example.co.uk", "example.co.uk"),
    ("www.townname.on.ca", "townname.on.ca"),
    ("google-analytics.com", "google-analytics.com"),
    ("192.168.0.10", "192.168.0.10"),
])
def test_shorten_domain(name, short):
    assert shorten_domain(name) == short


def test_shorten_domain_near_miss():
    assert shorten_domain("example-metrics.net") != shorten_domain("example-metrics.com")


def test_sentence_90_percent_rule():
    close = "We may use the information we collect for other purpose that we choose"  # punctuation, one letter
    far = "We may use the information collected for some other things we choose."
    assert sentence_similarity(close, SENTENCE) >= 0.95
    assert 0.80 <= sentence_similarity(far, SENTENCE) < 0.90  # a near miss, not a match
    assert sentences_match(close, SENTENCE) and not sentences_match(far, SENTENCE)
    assert sentences_match(SENTENCE.upper().replace(" ", "   "), SENTENCE)  # case and spacing ignored


# Long sentences (200+ characters after cleaning). difflib's automatic "junk"
# rule once undercounted near-exact long quotes (runs/reports/autojunk-check.md):
# one missing word scored 77.8%. Made-up sentences only.
LONG = ("The Harbour Lane Allotment Society records the plot number, address and telephone "
        "number of every gardener on its waiting list, and it passes these details to the "
        "parish council only when a plot becomes free and the council asks for them.")
LONG_OTHER = ("Visitors to the windmill museum may photograph the grinding stones and the sails "
              "from the public footpath, but flash photography inside the mill is not allowed "
              "because it disturbs the barn owls nesting under the roof beams there.")
SHORT = "Gardeners can ask the society secretary to see the details we keep about them."


def test_long_sentences_are_long_enough():
    assert len(normalise_sentence(LONG)) >= 200 and len(normalise_sentence(LONG_OTHER)) >= 200
    assert len(normalise_sentence(SHORT)) < 200


def test_long_sentence_with_one_word_missing_still_matches():
    # Every word in turn: whether the old rule undercounted depended on which word was missing.
    words = LONG.split(" ")
    for n in range(len(words)):
        shorter = " ".join(words[:n] + words[n + 1:])
        assert sentence_similarity(LONG, shorter) >= 0.90, f"without {words[n]!r}"


def test_long_sentence_punctuation_and_capitals_ignored():
    assert sentence_similarity(LONG, LONG.upper().replace(",", ";").replace(".", "!")) == 1.0


def test_short_sentence_scores_as_before():
    # Below 200 characters the junk rule never applied, so the old result
    # (difflib's default) and the scorer's must be identical.
    missing = SHORT.replace(" secretary", "", 1)
    old = SequenceMatcher(None, normalise_sentence(SHORT), normalise_sentence(missing)).ratio()
    assert sentence_similarity(SHORT, missing) == old
    assert sentences_match(SHORT, missing)


def test_unrelated_long_sentences_do_not_match():
    assert sentence_similarity(LONG, LONG_OTHER) < 0.70


def test_cookie_wildcard_and_case():
    s = score_site(key(), [f("R4", {"kind": "cookie", "name": "_xa_ABC"})])
    assert s.hits == ["P1"]
    for name in ("_XA_ABC", "_xb", "_xax"):  # case matters; other names do not match
        assert score_site(key(), [f("R4", {"kind": "cookie", "name": name})]).hits == []


def test_domain_alias_hits_with_subdomain_and_url():
    s = score_site(key(), [f("R4", {"kind": "domain", "name": "https://www.example-metrics.com/c"})])
    assert s.hits == ["P1"]
    # Same name but the wrong kind: a cookie called like the domain is no hit.
    assert score_site(key(), [f("R4", {"kind": "cookie", "name": "example-metrics.com"})]).hits == []


def test_r4_and_r5_stay_separate():
    s = score_site(key(), [f("R5", {"kind": "cookie", "name": "_xa"})])
    assert s.hits == [] and s.false_alarms == 1 and "P1" in s.misses


def test_r7_needs_both_parts():
    def add_r7(raw):
        raw["issues"].append({
            "id": "P4", "issue_type": "R7",
            "location": {"sentence": "We never use advertising cookies on this site.", "kind": "cookie", "name": "_ad"},
            "aliases": {"sentence": [], "target": [{"kind": "domain", "name": "ads.example-network.net"}]}})
    k = key(add_r7)
    claim = "We never use advertising cookies on this site."
    assert score_site(k, [f("R7", {"sentence": claim, "kind": "cookie", "name": "_ad"})]).hits == ["P4"]
    assert score_site(k, [f("R7", {"sentence": claim, "kind": "domain", "name": "px.ads.example-network.net"})]).hits == ["P4"]
    wrong_target = score_site(k, [f("R7", {"sentence": claim, "kind": "cookie", "name": "_other"})])
    wrong_claim = score_site(k, [f("R7", {"sentence": "We keep records for two years.", "kind": "cookie", "name": "_ad"})])
    assert wrong_target.hits == [] and wrong_target.false_alarms == 1
    assert wrong_claim.hits == [] and wrong_claim.false_alarms == 1


def test_duplicates_of_a_hit_count_once():
    s = score_site(key(), [
        f("R4", {"kind": "cookie", "name": "_xa"}),
        f("R4", {"kind": "cookie", "name": "_xa_ABC"}),
        f("R4", {"kind": "domain", "name": "stats.example-metrics.com"}),
    ])
    assert totals(s) == (1, 0, 2)


def test_identical_false_alarms_count_once():
    s = score_site(key(), [f("R1", {"element": "retention"}), f("R1", {"element": "retention"})])
    assert s.false_alarms == 1
    # Same location, different type: two different false alarms.
    s = score_site(key(), [f("R4", {"kind": "cookie", "name": "_zz"}), f("R5", {"kind": "cookie", "name": "_zz"})])
    assert s.false_alarms == 2


def test_decoy_counts_only_for_its_listed_types():
    s = score_site(key(), [f("R3", {"domain": "www.example-fonts.com"})])
    assert s.false_alarms == 1 and s.decoys_flagged == {"D2"}
    s = score_site(key(), [f("R4", {"kind": "domain", "name": "cdn.example-fonts.com"})])
    assert s.false_alarms == 1 and s.decoys_flagged == set()


def test_borderline_is_neutral():
    s = score_site(key(), [f("R3", {"domain": "widgets.example-chat.io"})])
    assert totals(s) == (0, 0, 3) and s.borderline_flagged == {"B1"}


def test_empty_list_scores_all_misses():
    s = score_site(key(), [])
    assert totals(s) == (0, 0, 3) and s.status == "ok"


def test_failed_run_is_listed_and_counts_as_misses():
    log = {"arm": "A", "site_id": "demo-01", "outcome": "schema_failure", "findings": None,
           "usage": {"input_tokens": 100, "output_tokens": 10}, "cost": {"usd": 0.0003}, "seconds": 2.0,
           "warnings": [], "missing": [], "error": "findings[0].issue_type: 'R9' is not one of R1-R7"}
    s = score_log(key(), log)
    assert s.status == "failed (schema_failure)" and totals(s) == (0, 0, 3)
    form = render("A", [s], {"demo-01": key()}, "keys/", [])
    assert "demo-01   failed (schema_failure)" in form
    assert "Failed runs: demo-01" in form


def test_form_shows_counts_but_no_key_content_unless_details():
    s = score_site(key(), [f("R2", {"sentence": SENTENCE})])
    s.log = {"prompt": {"version": "p@1"}, "rubric": {"version": "r@1"}, "model_served": "m", "effort": "high",
             "usage": {"input_tokens": 1, "output_tokens": 1}, "cost": {"usd": 0.01}, "seconds": 1.0}
    plain = render("A", [s], {"demo-01": key()}, "keys/", [])
    assert "_xa" not in plain and "missed P1" not in plain and "precision" in plain
    detailed = render("A", [s], {"demo-01": key()}, "keys/", [], details=True)
    assert "missed P1" in detailed


@pytest.mark.parametrize("edit, message", [
    (lambda r: r.update(answer="x"), "answer"),
    (lambda r: r["issues"][0]["aliases"].append({"kind": "cookie", "name": "sessionid"}), "share a location"),
    (lambda r: r["issues"].append({"id": "P9", "issue_type": "R4", "location": {"kind": "cookie", "name": "_xa_1"}}),
     "share a location"),
    (lambda r: r["issues"][0].update(location={"domain": "x.com"}), "kind"),
    (lambda r: r["issues"].append({"id": "P1", "issue_type": "R1", "location": {"element": "contact"}}), "duplicate ids"),
], ids=["unknown field", "alias overlaps a decoy", "issue overlaps an alias", "wrong shape", "duplicate id"])
def test_bad_keys_are_refused(edit, message):
    with pytest.raises(Exception, match=message):
        key(edit)


def test_key_file_name_must_match_site(tmp_path):
    (tmp_path / "demo-02.json").write_text(json.dumps(KEY), encoding="utf-8")
    with pytest.raises(KeyError_, match="site_id"):
        load_key(tmp_path, "demo-02")
    assert load_key(tmp_path, "demo-03") is None


def test_run_picks_latest_log_of_the_arm_and_lists_sites_without_runs(tmp_path):
    keys_dir, runs_dir = tmp_path / "keys", tmp_path / "runs"
    keys_dir.mkdir()
    for site in ("demo-01", "demo-02"):
        k = dict(KEY, site_id=site)
        (keys_dir / f"{site}.json").write_text(json.dumps(k), encoding="utf-8")
    (runs_dir / "demo-01").mkdir(parents=True)
    old = {"arm": "A", "site_id": "demo-01", "outcome": "ok", "findings": []}
    new = {"arm": "A", "site_id": "demo-01", "outcome": "ok", "findings": [f("R6", "consent_banner")]}
    other_arm = {"arm": "B", "site_id": "demo-01", "outcome": "ok", "findings": []}
    for name, log in (("2026-12-13T100000Z", old), ("2026-12-14T100000Z", new), ("2026-12-15T100000Z", other_arm)):
        (runs_dir / "demo-01" / f"{name}.json").write_text(json.dumps(log), encoding="utf-8")

    scores, keys, notes = run(keys_dir, "A", runs_dir=runs_dir)
    by_site = {s.site_id: s for s in scores}
    assert by_site["demo-01"].hits == ["P3"]  # the newest arm-A log, not arm B's
    assert by_site["demo-02"].status == "no run"
    assert any("demo-02: no run" in n for n in notes)


# Nick, 22 Dec: runs under different rubric versions never go into one table
# by default; an explicit option allows it (for the old v0.1 logs).

def _two_rubric_versions(tmp_path):
    keys_dir, runs_dir = tmp_path / "keys", tmp_path / "runs"
    keys_dir.mkdir()
    for site, version in (("demo-01", "rubric@v0.1"), ("demo-02", "rubric@v0.2")):
        (keys_dir / f"{site}.json").write_text(json.dumps(dict(KEY, site_id=site)), encoding="utf-8")
        (runs_dir / site).mkdir(parents=True)
        log = {"arm": "A", "site_id": site, "outcome": "ok", "findings": [], "rubric": {"version": version}}
        (runs_dir / site / "2026-12-22T100000Z.json").write_text(json.dumps(log), encoding="utf-8")
    return keys_dir, runs_dir


def test_mixed_rubric_versions_are_refused(tmp_path):
    keys_dir, runs_dir = _two_rubric_versions(tmp_path)
    with pytest.raises(SystemExit, match="different rubric versions"):
        run(keys_dir, "A", runs_dir=runs_dir)


def test_mixed_rubric_versions_allowed_with_the_option(tmp_path):
    keys_dir, runs_dir = _two_rubric_versions(tmp_path)
    scores, _, notes = run(keys_dir, "A", runs_dir=runs_dir, allow_mixed_rubrics=True)
    assert len(scores) == 2
    assert any("rubric@v0.1" in n and "rubric@v0.2" in n for n in notes)


# Plan v0.2: results of different model versions are never pooled. Unlike the
# rubric rule above, no option allows it.

def _two_models(tmp_path, rubrics=("rubric@v0.3", "rubric@v0.3")):
    """demo-01 has an old and a new run, demo-02 only an old one, as after a
    partial rerun. The new run failed, so it names no answering model."""
    keys_dir, runs_dir = tmp_path / "keys", tmp_path / "runs"
    keys_dir.mkdir()
    old = {"model_requested": "model-old", "model_served": "model-old", "outcome": "ok", "findings": []}
    new = {"model_requested": "model-new", "model_served": None, "outcome": "api_error", "findings": None}
    for site, name, log, rubric in (("demo-01", "2026-12-25T100000Z", old, rubrics[0]),
                                    ("demo-01", "2026-12-26T100000Z", new, rubrics[1]),
                                    ("demo-02", "2026-12-25T100000Z", old, rubrics[0])):
        (keys_dir / f"{site}.json").write_text(json.dumps(dict(KEY, site_id=site)), encoding="utf-8")
        (runs_dir / site).mkdir(parents=True, exist_ok=True)
        log = {"arm": "A", "site_id": site, "rubric": {"version": rubric}, **log}
        (runs_dir / site / f"{name}.json").write_text(json.dumps(log), encoding="utf-8")
    return keys_dir, runs_dir


def test_mixed_models_are_refused_and_the_sites_are_named(tmp_path):
    keys_dir, runs_dir = _two_models(tmp_path)
    with pytest.raises(SystemExit) as stop:
        run(keys_dir, "A", runs_dir=runs_dir)
    assert "different models" in str(stop.value)
    assert "model-new: demo-01" in str(stop.value) and "model-old: demo-02" in str(stop.value)


def test_the_rubric_option_does_not_allow_mixed_models(tmp_path):
    keys_dir, runs_dir = _two_models(tmp_path, rubrics=("rubric@v0.2", "rubric@v0.3"))
    with pytest.raises(SystemExit, match="different models"):
        run(keys_dir, "A", runs_dir=runs_dir, allow_mixed_rubrics=True)


def test_each_model_can_still_be_scored_alone(tmp_path):
    keys_dir, runs_dir = _two_models(tmp_path)
    new, _, _ = run(keys_dir, "A", sites=["demo-01"], runs_dir=runs_dir)
    assert [s.status for s in new] == ["failed (api_error)"]
    old_logs = [runs_dir / site / "2026-12-25T100000Z.json" for site in ("demo-01", "demo-02")]
    old, _, _ = run(keys_dir, "A", run_files=old_logs)
    assert [s.status for s in old] == ["ok", "ok"]


# Decision Q8 (19 Dec): a failed run is left out of the false-signal rate, in
# both the decoys flagged and the decoys total, like a site with no run. The
# form prints the number of failed runs next to the rate. F1 is unchanged.

def failed_log(site):
    return {"arm": "A", "site_id": site, "outcome": "schema_failure", "findings": None}


def rate_line(form):
    return next(line for line in form.splitlines() if line.startswith("False-signal rate:"))


def test_failed_run_is_left_out_of_the_false_signal_rate():
    k2 = key(lambda r: r.update(site_id="demo-02"))
    ok = score_log(key(), {"arm": "A", "site_id": "demo-01", "outcome": "ok",
                           "findings": [f("R4", {"kind": "cookie", "name": "sessionid"})]})  # flags decoy D1
    failed = score_log(k2, failed_log("demo-02"))
    form = render("A", [ok, failed], {"demo-01": key(), "demo-02": k2}, "keys/", [])
    assert rate_line(form) == "False-signal rate: 1 of 2 decoys flagged = 0.50 (above the 20% limit); failed runs: 1"
    # F1 as before: the failed site's 3 planted issues are still misses.
    assert "TP 0, FP 1, FN 6" in form and "F1 without failed sites" in form


def test_no_failed_runs_prints_zero():
    s = score_log(key(), {"arm": "A", "site_id": "demo-01", "outcome": "ok", "findings": []})
    form = render("A", [s], {"demo-01": key()}, "keys/", [])
    assert rate_line(form) == "False-signal rate: 0 of 2 decoys flagged = 0.00 (within the 20% limit); failed runs: 0"


def test_rate_is_na_when_every_site_failed_or_had_no_run():
    k2 = key(lambda r: r.update(site_id="demo-02"))
    failed = score_log(key(), failed_log("demo-01"))
    no_run = SiteScore(site_id="demo-02", status="no run", decoys_total=2)
    form = render("A", [failed, no_run], {"demo-01": key(), "demo-02": k2}, "keys/", [])
    assert rate_line(form) == "False-signal rate: 0 of 0 decoys flagged = n/a; failed runs: 1"


# Clean-control key (Q7): no planted issues, one decoy of each type R1 to R7.
# R4 and R5 share one decoy; R6 appears once, because every R6 location matches.
CLEAN_SENTENCE = "Volunteers' first names are shown on the rota board in the community hall."
CLEAN_CLAIM = "The booking page sets no cookies before you choose."
CLEAN_KEY = {
    "site_id": "demo-clean",
    "key_version": "demo-clean@test",
    "written": "2026-12-19",
    "issues": [],
    "decoys": [
        {"id": "C1", "issue_types": ["R1"], "location": {"element": "retention"}},
        {"id": "C2", "issue_types": ["R2"], "location": {"sentence": CLEAN_SENTENCE}},
        {"id": "C3", "issue_types": ["R3"], "location": {"domain": "maps.example-tiles.org"}},
        {"id": "C4", "issue_types": ["R4", "R5"], "location": {"kind": "cookie", "name": "hall_lang"}},
        {"id": "C5", "issue_types": ["R6"], "location": "consent_banner"},
        {"id": "C6", "issue_types": ["R7"], "location": {"sentence": CLEAN_CLAIM, "kind": "cookie", "name": "booking_sid"}},
    ],
}
# One finding per type, each on a decoy: type -> (finding, decoy it should flag).
CLEAN_FINDINGS = {
    "R1": (f("R1", {"element": "retention"}), "C1"),
    "R2": (f("R2", {"sentence": CLEAN_SENTENCE}), "C2"),
    "R3": (f("R3", {"domain": "www.example-tiles.org"}), "C3"),
    "R4": (f("R4", {"kind": "cookie", "name": "hall_lang"}), "C4"),
    "R5": (f("R5", {"kind": "cookie", "name": "hall_lang"}), "C4"),
    "R6": (f("R6", "consent_banner"), "C5"),
    "R7": (f("R7", {"sentence": CLEAN_CLAIM, "kind": "cookie", "name": "booking_sid"}), "C6"),
}


def clean_key(site_id="demo-clean"):
    return Key.model_validate(dict(copy.deepcopy(CLEAN_KEY), site_id=site_id))


def clean_ok_log(site_id="demo-clean"):
    return {"arm": "A", "site_id": site_id, "outcome": "ok",
            "findings": [finding for finding, _ in CLEAN_FINDINGS.values()]}


def test_clean_control_key_loads(tmp_path):
    (tmp_path / "demo-clean.json").write_text(json.dumps(CLEAN_KEY), encoding="utf-8")
    k = load_key(tmp_path, "demo-clean")
    assert k.issues == [] and [d.id for d in k.decoys] == ["C1", "C2", "C3", "C4", "C5", "C6"]


@pytest.mark.parametrize("issue_type", sorted(CLEAN_FINDINGS))
def test_clean_control_finding_on_a_decoy_is_a_false_alarm(issue_type):
    finding, decoy = CLEAN_FINDINGS[issue_type]
    s = score_site(clean_key(), [finding])
    assert totals(s) == (0, 1, 0) and s.decoys_flagged == {decoy}


def test_clean_control_near_miss_flags_no_decoy():
    s = score_site(clean_key(), [f("R1", {"element": "contact"})])  # another element: no decoy
    assert totals(s) == (0, 1, 0) and s.decoys_flagged == set()


def test_clean_control_alone_precision_zero_recall_and_f1_na():
    s = score_log(clean_key(), clean_ok_log())
    # R4 and R5 on the same cookie are different types, so both count: 7 false alarms, 6 decoys.
    assert totals(s) == (0, 7, 0) and len(s.decoys_flagged) == 6
    assert prf(0, 7, 0) == (0.0, None, None)  # TP + FN = 0: nothing to divide for recall
    form = render("A", [s], {"demo-clean": clean_key()}, "keys/", [])
    assert "precision 0.00, recall n/a, F1 n/a (pooled, strict; TP 0, FP 7, FN 0)" in form
    assert rate_line(form) == "False-signal rate: 6 of 6 decoys flagged = 1.00 (above the 20% limit); failed runs: 0"


def test_clean_control_run_with_no_findings_is_perfect():
    s = score_log(clean_key(), {"arm": "A", "site_id": "demo-clean", "outcome": "ok", "findings": []})
    assert totals(s) == (0, 0, 0) and s.decoys_flagged == set()
    form = render("A", [s], {"demo-clean": clean_key()}, "keys/", [])
    # Nothing found and nothing to find: every ratio has a zero denominator.
    assert "precision n/a, recall n/a, F1 n/a (pooled, strict; TP 0, FP 0, FN 0)" in form
    assert rate_line(form) == "False-signal rate: 0 of 6 decoys flagged = 0.00 (within the 20% limit); failed runs: 0"


def test_clean_control_failed_run_left_out_of_rate():
    ok = score_log(clean_key(), clean_ok_log())
    failed = score_log(clean_key("demo-clean-2"), failed_log("demo-clean-2"))
    keys = {"demo-clean": clean_key(), "demo-clean-2": clean_key("demo-clean-2")}
    form = render("A", [ok, failed], keys, "keys/", [])
    assert rate_line(form) == "False-signal rate: 6 of 6 decoys flagged = 1.00 (above the 20% limit); failed runs: 1"
    # No planted issues, so the failed clean site adds no misses.
    assert "TP 0, FP 7, FN 0" in form and "F1 without failed sites" in form
