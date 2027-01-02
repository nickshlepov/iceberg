"""Two captures of one real website compared (src/real/differences.py), on records
written by hand with known differences. Nothing here starts a browser.
"""
import copy
import json

import pytest

from src.real import capture as capture_module
from src.real import bundle, differences
from src.real.capture import NotReady, main, write_json
from src.real.complete import judge
from src.real.differences import compare, compare_last_two, cookie_key, host_key, show
from tests.test_real_complete import NO_BANNER, control, good_record

FIRST, SECOND = "2027-01-04T15:00:00+00:00", "2027-01-04T17:00:00+00:00"


def record_at(moment, change=None):
    record = copy.deepcopy(good_record())
    record["captured_at"] = moment
    if change:
        change(record)
    record["verdict"] = judge(record)
    return record


def pair(change=None, first=None):
    return compare(record_at(FIRST, first), record_at(SECOND, change))


def seen(record, visit="before_choice"):
    return record["visits"][visit]["record"]


def cookie(name, domain=".x.ca"):
    return {"name": name, "domain": domain, "path": "/", "expires_in_days": 1.0, "http_only": False, "partitioned": False}


def request(host, phase="before_click", domain="outside"):
    return {"host": host, "path": "/", "resource_type": "script", "phase": phase, "source": "page", "domain": domain}


def items(result):
    return {(d["where"], d["what"], d["item"], d["only_in"]) for d in result["differences"]}


def test_two_equal_captures_are_the_same():
    result = pair()
    assert result["same"] is True and result["result"] == "same" and result["differences"] == [] and result["notes"] == []
    assert "the same by the plan" in show(result)


def text_changed(r):
    seen(r)["notice"]["blocks"][1]["text"] = "We use your name to reply. We sell it."


def no_reject(r):
    r["visits"]["after_reject"] = {"not_made": "no way to reject was offered"}
    r["sheet"]["banner"] = {**r["sheet"]["banner"], "controls": [control("Accept")], "reject": None}
    r["banner"]["controls"] = r["banner"]["controls"][:1]


KNOWN = {  # what is different in the second capture -> the differences
    "cookie more": (lambda r: seen(r)["cookies"].append(cookie("_fbp")), {("before_choice", "cookie", "_fbp (this website)", 2)}),
    "cookie gone after Reject": (lambda r: seen(r, "after_reject")["cookies"].clear(), {("after_reject", "cookie", "_ga (this website)", 1)}),
    "same cookie name, other company": (lambda r: seen(r)["cookies"][0].update(domain=".other.com"),
                                        {("before_choice", "cookie", "_ga (this website)", 1), ("before_choice", "cookie", "_ga (other.com)", 2)}),
    "domain more": (lambda r: seen(r)["requests"].append(request("cdn.maps.example")), {("before_choice", "outside domain", "cdn.maps.example", 2)}),
    "domain after Accept": (lambda r: seen(r, "after_accept")["requests"].append(request("ads.example", "after_click")),
                            {("after_accept", "outside domain", "ads.example", 2)}),
    "button changed": (lambda r: (r["banner"]["controls"][1].update(label="Refuse"), r["sheet"]["banner"]["controls"][1].update(label="Refuse")),
                       {("banner", "control", "button: Reject", 1), ("banner", "control", "button: Refuse", 2)}),
    "text changed": (text_changed, {("privacy text", "passage", "We use your name to reply. We keep it for a year.", 1),
                                    ("privacy text", "passage", "We use your name to reply. We sell it.", 2)}),
    "no way to reject any more": (no_reject, {("banner", "control", "button: Reject", 1), ("after_reject", "visit", "the visit: made", 1),
                                              ("after_reject", "visit", "the visit: not made", 2)}),
}


@pytest.mark.parametrize("name", KNOWN)
def test_each_known_difference_is_found_and_nothing_else(name):
    change, expected = KNOWN[name]
    result = pair(change)
    assert items(result) == expected
    assert result["complete"] == [True, True] and result["result"] == "different" and result["same"] is False
    swapped = pair(first=change)  # the other way round
    assert items(swapped) == {(a, b, c, 3 - side) for a, b, c, side in expected}


RULES = {  # what may pass with Nick's written explanation
    "cookie more": {"never"}, "cookie gone after Reject": {"never"}, "same cookie name, other company": {"never"}, "domain more": {"may"},
    "domain after Accept": {"may"}, "button changed": {"never"}, "text changed": {"ask"}, "no way to reject any more": {"never"}}


@pytest.mark.parametrize("name", KNOWN)
def test_which_differences_an_explanation_may_settle(name):
    result = pair(KNOWN[name][0])
    assert {d["rule"] for d in result["differences"]} == RULES[name]
    words = {"never": "<td>no, never</td>", "may": "<td>yes</td>", "ask": "<td>only if it touches no R1 element</td>"}
    assert all(words[r] in show(result) for r in RULES[name])


@pytest.mark.parametrize("change, rule", [
    (lambda r: seen(r)["requests"].append(request("www.googletagmanager.com")), "never"),
    (lambda r: seen(r)["requests"].append(request("x.adsrvr.org")), "never"),          # only in the tracker table
    (lambda r: seen(r)["requests"].append(request("tile.openstreetmap.org")), "never"),  # only in the reference list
    (lambda r: seen(r)["requests"].append(request("maps.google.com")), "never"),       # the company counts, not the host
    (lambda r: seen(r)["cookies"].append(cookie("vuid")), "never"),                    # only in the reference list
    (lambda r: seen(r)["cookies"].append(cookie("__qca")), "never"),                   # only in the tracker table
    (lambda r: seen(r)["cookies"].append(cookie("unknown", ".linkedin.com")), "never"),  # an unknown name of a known company
    (lambda r: seen(r)["cookies"].append(cookie("PHPSESSID")), "may"),                 # listed, but of the website itself
    (lambda r: seen(r)["cookies"].append(cookie("unknown")), "may"),
    (lambda r: seen(r)["requests"].append(request("cdn.notgoogle.example")), "may")])
def test_companies_of_the_table_and_the_list_are_known(change, rule):
    assert [d["rule"] for d in pair(change)["differences"]] == [rule]


def test_the_list_for_real_websites_counts_as_soon_as_it_exists(tmp_path, monkeypatch):
    def change(r):
        seen(r)["requests"].append(request("fonts.example"))
    assert pair(change)["differences"][0]["rule"] == "may"
    write_json(tmp_path / "real.json", {"cookies": [], "domains": [{"match": "fonts.example", "run_by": "Fonts"}]})
    monkeypatch.setattr(bundle, "REFERENCE_FILE", tmp_path / "real.json")
    assert pair(change)["differences"][0]["rule"] == "never"


def test_changing_parts_of_names_are_ignored():
    def names(number, host):
        def change(r):
            seen(r)["cookies"] += [cookie(f"_ga_{number}"), cookie(f"visid_incap_{number}99")]
            seen(r)["requests"].append(request(host))
        return change
    result = pair(names("AB12345678", "rr1.video.example"), names("ZZ87654321", "rr7.video.example"))
    assert result["same"] and result["differences"] == []


@pytest.mark.parametrize("name, key", [
    ("_ga", "_ga"), ("_gid", "_gid"), ("_ga_G-TEST", "_ga_*"), ("_hjSession_12", "_hjSession_*"), ("PHPSESSID", "PHPSESSID"),
    ("id_0f8fad5b-d9cb-469f-a165-70867728950e", "id_*"), ("TS01abcd1234", "TS*"), ("visitor_123456", "visitor_*"),
    ("consent_2", "consent_2"), ("cookie_policy", "cookie_policy")])
def test_key_of_a_cookie(name, key):
    assert cookie_key(name) == key


def test_key_of_a_domain_keeps_trackers_apart():
    assert host_key("fonts.example.com") == "example.com" and host_key("www.town.on.ca") == "town.on.ca"
    assert host_key("region1.google-analytics.com") == "google-analytics.com"
    # Merged into google.com, a tracker would hide behind a map.
    assert host_key("analytics.google.com") == "analytics.google.com" != host_key("maps.google.com")
    result = pair(lambda r: seen(r)["requests"].append(request("analytics.google.com")),
                  lambda r: seen(r)["requests"].append(request("maps.google.com")))
    assert len(result["differences"]) == 2


def test_only_evidence_is_compared():
    """After a choice, what came before the click is no evidence; nor is a confirmed own domain."""
    def change(r):
        seen(r, "after_reject")["requests"].append(request("early.example"))
        seen(r)["requests"].append(request("x-pools.ca", domain="confirmed"))
    assert pair(change)["same"]


def test_incomplete_captures_are_never_the_same():
    def broken(r):
        seen(r)["settling"][0]["settled"] = False
    result = pair(broken)
    assert result["differences"] == [] and result["complete"] == [True, False]
    assert result["same"] is False and result["result"] == "capture problem" and "INCOMPLETE" in show(result)
    both = pair(broken, broken)
    assert both["same"] is False
    edited = record_at(SECOND, broken)
    edited["verdict"]["whole"] = {"complete": True, "open": []}  # written in by hand
    assert compare(record_at(FIRST), edited)["result"] == "capture problem"


def test_a_failed_click_is_no_evidence():
    def failed(r):
        seen(r, "after_reject")["choice"].update(result="failed", state=None, reason="x")
    result = pair(failed)
    assert ("after_reject", "visit", "the visit: failed", 2) in items(result) and result["result"] == "capture problem"


def test_a_site_without_a_banner():
    def none(r):
        r["sheet"]["banner"], r["banner"] = NO_BANNER, {"present": False}
        for v in ("after_reject", "after_accept"):
            r["visits"][v] = {"not_made": "no banner"}
    assert pair(none, none)["same"]
    assert ("banner", "control", "button: Accept", 1) in items(pair(none))


@pytest.mark.parametrize("moment, why", [
    ("2027-01-04T15:59:00+00:00", "less than one hour"), ("2027-01-05T17:00:00+00:00", "not from the same day"),
    ("2027-01-04T13:00:00+00:00", "less than one hour")])  # in the wrong order
def test_the_pair_must_be_valid(moment, why):
    result = compare(record_at(FIRST), record_at(moment))
    assert result["result"] == "not a valid pair" and not result["same"] and why in " ".join(result["why_no_pair"])


def test_a_trial_and_a_real_capture_are_no_pair():
    assert pair(lambda r: r.update(test=False))["result"] == "not a valid pair"


def test_what_may_explain_a_difference_is_noted():
    result = pair(lambda r: (r.update(browser="160"), r["sheet"]["domains"]["outside"].append("y.ca"), r["banner"].update(text="New")))
    assert result["same"] and len(result["notes"]) == 3  # notes are no part of the test


def test_text_from_the_website_is_shown_as_text():
    page = show(pair(lambda r: seen(r)["notice"]["blocks"].append({"kind": "paragraph", "level": None, "text": "<script>x</script>", "part": 1})))
    assert "<script" not in page and "&lt;script&gt;" in page


def test_the_command(tmp_path, monkeypatch, capsys):
    opened = []
    monkeypatch.setattr(capture_module, "folder_of", lambda site: tmp_path)
    monkeypatch.setattr(differences.webbrowser, "open", opened.append)
    write_json(tmp_path / "captures" / "2027-01-04T150000Z.json", record_at(FIRST))
    assert main(["compare", "practice-01"]) == 1 and "two captures" in capsys.readouterr().out
    write_json(tmp_path / "captures" / "2027-01-04T170000Z.json", record_at(SECOND, KNOWN["cookie more"][0]))
    with pytest.raises(NotReady):
        differences.last_two(tmp_path, "2027-01-03")
    assert main(["compare", "practice-01"]) == 0 and len(opened) == 1
    message = compare_last_two(tmp_path, opened.append)
    assert message.startswith("different: 1 difference(s)") and opened[0].endswith("/comparisons/2027-01-04T170000Z.html")
    saved = json.loads((tmp_path / "comparisons" / "2027-01-04T170000Z.json").read_text(encoding="utf-8"))
    assert saved["same"] is False and len(saved["differences"]) == 1 and len(saved["captures"]) == 2
    assert "x.ca" not in message and "_fbp" not in message
