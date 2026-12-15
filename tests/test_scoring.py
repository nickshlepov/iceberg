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
from src.scoring.score import prf, render, run, score_log, score_site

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
