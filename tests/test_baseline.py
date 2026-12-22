"""The rule-based baseline (plan/baseline-spec-v1.md), on small fake bundles.

One fake bundle per item in spec section 11. Sites are invented (demo-...)
and the tracker names are vendors from the public table that do not appear
on the dev sites, so nothing here is tuned to dev results. No test opens a
real bundle, a run log or a key, and none touches the network.
"""
import hashlib
import json
import re
import socket
from datetime import datetime, timezone

import pytest

from src.arms.findings import validate
from src.baseline import rules, run
from src.baseline.table import TABLE_FILE, load_table

RUBRIC = run.RUBRIC_FILE


@pytest.fixture(scope="module")
def table():
    return load_table()


def bundle(before=(), before_hosts=(), reject=(), reject_hosts=(), controls=None):
    """A fake bundle: cookie names and hosts per state, and banner controls
    as (type, label) pairs; controls=None means no banner."""
    def state(cookies, hosts):
        return {"cookies": [{"name": n, "domain": "demo.example", "path": "/", "expires_in_days": None,
                             "description": "No description available"} for n in cookies],
                "third_parties": [{"host": h, "description": "No description available"} for h in hosts]}
    banner = {"present": False} if controls is None else {
        "present": True, "text": "x", "controls": [{"type": t, "label": l} for t, l in controls]}
    return {"site": "demo-01", "banner": banner,
            "states": {"before_choice": state(before, before_hosts), "after_reject": state(reject, reject_hosts),
                       "after_accept": state((), ())}}


def found(b, table):
    """(issue_type, location) of every finding, after the schema check."""
    findings, warnings = validate(json.dumps({"findings": rules.find_all(b, table)}))
    assert warnings == []
    return [(f["issue_type"], f["location"]) for f in findings]


def cookie(name):
    return {"kind": "cookie", "name": name}


def domain(name):
    return {"kind": "domain", "name": name}


# ------------------------------------------------- spec section 11, one each

def test_necessary_or_unknown_cookie_is_not_flagged(table):
    names = ["sessionid", "csrftoken", "xyz_consent", "_unknown_x"]
    assert found(bundle(before=names, reject=names, before_hosts=["cdn.example.org"]), table) == []


def test_persisting_tracker_cookie_is_r5(table):
    assert ("R5", cookie("cto_bundle")) in found(bundle(before=["cto_bundle"], reject=["cto_bundle"]), table)


def test_request_only_r4_caught_by_host(table):
    assert found(bundle(before_hosts=["static.criteo.net"]), table) == [("R4", domain("static.criteo.net"))]
    assert found(bundle(before_hosts=["notcriteo.net"]), table) == []  # near miss


def test_request_only_r5_caught_by_host(table):
    assert found(bundle(reject_hosts=["analytics.tiktok.com"]), table) == [("R5", domain("analytics.tiktok.com"))]


def test_one_finding_per_vendor(table):
    b = bundle(before=["_pk_ses.1", "_pk_id.1"], before_hosts=["x.matomo.cloud"])
    assert found(b, table) == [("R4", cookie("_pk_id.1"))]  # first cookie in sorted order (decision 2A)


def test_r4_and_r5_on_the_same_vendor(table):
    b = bundle(before=["_pin_unauth"], reject=["_pin_unauth"])
    assert found(b, table) == [("R4", cookie("_pin_unauth")), ("R5", cookie("_pin_unauth"))]


def test_no_banner_gives_no_r6(table):
    assert found(bundle(controls=None), table) == []


def test_no_accept_control_gives_no_r6(table):
    assert found(bundle(controls=[("button", "Settings"), ("button", "Reject")]), table) == []


def test_accept_with_no_reject_gives_r6(table):
    assert found(bundle(controls=[("button", "Accept all"), ("button", "Manage")]), table) == [("R6", "consent_banner")]


def test_button_against_text_link_gives_r6(table):
    assert found(bundle(controls=[("button", "Accept"), ("link", "Reject")]), table) == [("R6", "consent_banner")]
    assert found(bundle(controls=[("button", "Accepter"), ("text", "Refuser")]), table) == [("R6", "consent_banner")]


def test_two_buttons_in_different_colours_give_no_r6(table):
    # Colour is not in the bundle at all: two buttons are two buttons.
    assert found(bundle(controls=[("button", "Accept all"), ("button", "Reject all")]), table) == []


# ------------------------------------------------- further rule checks

def test_location_uses_state_of_the_finding(table):
    # Decision 2A: a vendor with only a host after Reject is named by the host,
    # even if it had a cookie before the choice.
    b = bundle(before=["_ttp"], reject_hosts=["analytics.tiktok.com"])
    assert found(b, table) == [("R4", cookie("_ttp")), ("R5", domain("analytics.tiktok.com"))]


def test_r5_checked_without_a_banner(table):
    # Decision 4A: the spec applies R5 to the after-Reject state as it is.
    assert found(bundle(reject=["mp_demo"], controls=None), table) == [("R5", cookie("mp_demo"))]


def test_at_most_one_r6(table):
    b = bundle(controls=[("button", "Accept"), ("button", "Agree"), ("link", "Reject"), ("text", "Decline")])
    assert found(b, table) == [("R6", "consent_banner")]


def test_two_links_give_no_r6(table):
    assert found(bundle(controls=[("link", "Accept"), ("link", "Reject")]), table) == []


@pytest.mark.parametrize("label, accepted", [
    ("ACCEPT ALL", True), ("accept  all", True), ("J’accepte", True), ("J'accepte", True),
    ("Accept and continue", False), ("Accept!", False), ("Yes", False),
])
def test_label_matching(table, label, accepted):
    # Decision 3A: whole label, case and spacing ignored, curly apostrophe read as straight.
    assert (found(bundle(controls=[("button", label)]), table) == [("R6", "consent_banner")]) is accepted


def test_cookie_names_are_case_sensitive(table):
    assert found(bundle(before=["_PIN_UNAUTH"]), table) == []


def test_evidence_and_fixed_values(table):
    b = bundle(before=["cto_bundle"], before_hosts=["static.criteo.net"],
               controls=[("button", "Accept"), ("link", "Reject")])
    by_type = {f["issue_type"]: f for f in rules.find_all(b, table)}
    assert by_type["R4"]["evidence"] == ["before_choice#cookie:cto_bundle", "before_choice#host:static.criteo.net"]
    assert by_type["R6"]["evidence"] == ["banner", "banner#control:1", "banner#control:2"]
    for f in by_type.values():
        assert f["statement_kind"] == "observation" and f["confidence"] == 0.9


def test_same_bundle_same_findings(table):
    b = bundle(before=["_scid"], reject_hosts=["tr.snapchat.com"], controls=[("button", "OK")])
    assert rules.find_all(b, table) == rules.find_all(json.loads(json.dumps(b)), table)


# ------------------------------------------------- word lists never drift

def _rubric_list(which):
    text = RUBRIC.read_text(encoding="utf-8")
    m = re.search(rf"^{which} options \(fixed list\):(.*?)\.\n", text, re.S | re.M)
    assert m, f"{which} list not found in the rubric"
    return [w.strip() for w in re.split(r"[;,]", " ".join(m.group(1).split()))]


def test_word_lists_equal_the_rubric():
    assert _rubric_list("Accept") == rules.ACCEPT
    assert _rubric_list("Reject") == rules.REJECT
    assert len(rules.ACCEPT) == 10 and len(rules.REJECT) == 11  # the parse itself is checked too


# ------------------------------------------------- the run and its log

@pytest.fixture
def isolated(tmp_path, monkeypatch):
    """A fake bundle folder and a fake runs folder; nothing real is touched."""
    bundles, runs = tmp_path / "bundles", tmp_path / "runs"
    monkeypatch.setattr(run, "BUNDLES_DIR", bundles)
    monkeypatch.setattr(run, "RUNS_DIR", runs)

    def put(site, b, digest=None):
        folder = bundles / site
        folder.mkdir(parents=True)
        data = json.dumps(b).encode("utf-8")
        (folder / "bundle.json").write_bytes(data)
        (folder / "bundle.sha256").write_text(f"{digest or hashlib.sha256(data).hexdigest()}  bundle.json\n")
    return put


def _log(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_log_records_table_and_rubric_hashes(isolated):
    isolated("demo-01", bundle(before=["cto_bundle"]))
    log = _log(run.run_site("demo-01"))
    assert log["rule_table"]["sha256"] == _sha(TABLE_FILE)
    assert log["rule_table"]["file"] == "plan/tracker-table-v1.2.md"
    assert log["rubric"]["sha256"] == _sha(RUBRIC)
    assert log["spec"]["sha256"] == _sha(run.SPEC_FILE)
    assert log["arm"] == "baseline" and log["outcome"] == "ok" and log["cost"] == {"usd": 0.0}
    assert [f["issue_type"] for f in log["findings"]] == ["R4"]


def test_bundle_not_matching_its_fingerprint_is_refused(isolated):
    isolated("demo-01", bundle(), digest="0" * 64)
    log = _log(run.run_site("demo-01"))
    assert log["outcome"] == "bundle_error" and log["findings"] is None


def test_one_run_per_site(isolated):
    # Decision 7A: a second run after an ok run is refused; after a failed run it is allowed.
    isolated("demo-01", bundle(), digest="0" * 64)
    first = run.run_site("demo-01")
    assert _log(first)["outcome"] == "bundle_error"
    second = run.run_site("demo-01")  # allowed: the first run failed
    assert second != first and first.exists()  # a new log; the old one is kept
    isolated("demo-02", bundle())
    assert _log(run.run_site("demo-02"))["outcome"] == "ok"
    with pytest.raises(run.AlreadyRun):
        run.run_site("demo-02")


def test_one_run_per_site_and_rubric_version(isolated):
    # Nick, 22 Dec: an ok run under an older rubric does not block a run under
    # the current one; an ok run under the current rubric still does.
    isolated("demo-03", bundle())
    old = {"arm": "baseline", "site_id": "demo-03", "outcome": "ok", "findings": [],
           "rubric": {"version": "rubric@v0.1", "sha256": "0" * 64}}
    (run.RUNS_DIR / "demo-03").mkdir(parents=True)
    (run.RUNS_DIR / "demo-03" / "2026-12-18T000000Z.json").write_text(json.dumps(old), encoding="utf-8")
    log = _log(run.run_site("demo-03"))  # allowed: the earlier ok run used another rubric
    assert log["outcome"] == "ok" and log["rubric"]["version"] == run.RUBRIC_VERSION
    with pytest.raises(run.AlreadyRun):
        run.run_site("demo-03")


def test_two_runs_in_one_clock_tick_keep_both_logs(isolated, monkeypatch):
    # The clock stands still, as it can between two fast runs on Windows: the
    # second run must still get its own log, and the first must be kept.
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 18, 20, 40, 10, 847507, tzinfo=timezone.utc)
    monkeypatch.setattr(run, "datetime", FixedClock)
    isolated("demo-01", bundle(), digest="0" * 64)  # a failed run, so a second is allowed
    first = run.run_site("demo-01")
    second = run.run_site("demo-01")
    assert second != first and first.exists() and second.exists()
    assert _log(first)["outcome"] == _log(second)["outcome"] == "bundle_error"


def test_broken_table_is_logged_as_table_error(isolated, monkeypatch, tmp_path):
    broken = tmp_path / "table.md"
    broken.write_text("# not a table\n", encoding="utf-8")
    monkeypatch.setattr(run, "TABLE_FILE", broken)
    isolated("demo-01", bundle())
    log = _log(run.run_site("demo-01"))
    assert log["outcome"] == "table_error" and log["findings"] is None


def test_run_makes_no_network_connection(isolated, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    isolated("demo-01", bundle(before_hosts=["static.criteo.net"], controls=[("button", "OK")]))
    assert _log(run.run_site("demo-01"))["outcome"] == "ok"
