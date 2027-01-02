"""The gate sheet (src/real/gate.py): a capture compared with a made-up export of
Nick's own visit. Records and files are written by hand; one test fills in both
pages with a browser, on this computer only.
"""
import copy
import json
import threading

import pytest
from playwright.sync_api import sync_playwright

from src.real import capture as capture_module
from src.real import gate
from src.real.capture import NotReady, main, write_json
from src.real.complete import judge
from src.real.differences import day_of
from src.real.domains import SiteDomains
from src.real.gate import (FileProblem, check_answers, check_seen, compare_text, outcome, own_folder, read_cookie_names, read_export, read_text,
                           r1_field, render_result, render_seen, result_of, save_result, save_seen, serve_gate, to_tick, version_of)
from tests.test_real_complete import good_record
from tests.test_real_differences import FIRST, SECOND, cookie, request, seen, text_changed
from tests.test_real_visit import windowless

DAY = day_of(FIRST)
SITE = SiteDomains("https://x.ca/")
COPIED = "Menu\nPrivacy\nWe use your name to reply. We keep it for a year.\n"
SAW = {"banner": "yes", "controls": "Accept\r\nreject", "reject": "first", "accept": "first", "closed.reject": "yes", "closed.accept": "yes",
       "notice": "yes", "odd": "no"}
GOOD = {"missed": "no", "second": "same", "marked": "rightly"}


def form(fields, **changes):
    return {k.replace("__", "."): [v] for k, v in {**fields, **changes}.items() if v is not None}


def export(*urls, when="2027-01-04T15:20:00.123Z", **more):
    return {"log": {"creator": {"name": "WebInspector"}, "entries": [
        {"startedDateTime": when, "request": {"url": u, "cookies": [{"name": "s", "value": "secretvalue"}]}, "response": {"status": 200, **more}} for u in urls]}}


def site(folder, change=None, second=None):
    """Two complete captures and Nick's files, which agree with them."""
    for moment, changes in ((FIRST, change), (SECOND, second or change)):
        record = copy.deepcopy(good_record())
        record["captured_at"] = moment
        seen(record)["notice"]["parts"] = [{"skipped": [{"place": "menu", "text": "Menu"}]}]
        if changes:
            changes(record)
        record["verdict"] = judge(record)
        write_json(folder / "captures" / f"{moment[:10]}T{moment[11:13]}0000Z.json", record)
    write_json(folder / "sheet.json", {"home": "https://x.ca/", "domains": {"own": {}, "outside": []}})
    own = folder / "browser" / DAY
    write_json(own / "before.har", export("https://x.ca/?visitor=77", "https://www.google-analytics.com/g/collect?cid=123", "data:image/png,x"))
    write_json(own / "reject.har", export("https://x.ca/privacy"))
    write_json(own / "accept.har", export("https://x.ca/privacy", "https://region1.google-analytics.com/g"))
    for name in ("before", "reject", "accept"):
        (own / f"{name}-cookies.txt").write_text("_ga\tGA1.1.secretvalue\t.x.ca\n", encoding="utf-8")
    (own / "privacy.txt").write_text(COPIED, encoding="utf-8")
    return own


@pytest.fixture(autouse=True)
def on_that_day(monkeypatch):
    monkeypatch.setattr(capture_module, "_today", lambda: DAY)
    monkeypatch.setattr(gate, "_today", lambda: DAY)


def no_page(address):
    """Where a refusal is expected. Without this the test would wait for an answer for ever."""
    pytest.fail("a page was opened")


def locked(folder, own, **changes):
    saved, page = save_seen("gate-01", folder, own, form(SAW, **changes))
    assert (own / "seen.json").exists(), page
    return json.loads((own / "seen.json").read_text(encoding="utf-8"))


def result(folder, change=None, second=None, files=None, **changes):
    own = site(folder, change, second)
    for name, content in (files or {}).items():
        write_json(own / name, content) if isinstance(content, dict) else (own / name).write_text(content, encoding="utf-8")
    return result_of(folder, own, locked(folder, own, **changes)), own


def groups(found, visit="before_choice"):
    return {g: sorted(v) for g, v in found["browser"]["visits"][visit]["domains"].items()}


# --- the whole way, with a browser ---

def test_both_pages_in_a_browser(tmp_path):
    own = site(tmp_path, lambda r: seen(r)["cookies"].append(cookie("_fbp")))
    opened, urls, messages = threading.Event(), [], []
    threading.Thread(target=lambda: messages.append(serve_gate("gate-01", tmp_path, lambda u: (urls.append(u), opened.set()))), daemon=True).start()
    assert opened.wait(10)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=windowless())
        page = browser.new_page()

        def nothing_chosen():
            return page.locator("input:checked").count() == 0 and all(s.input_value() == "" for s in page.locator("select, textarea").all())
        page.goto(urls[0])
        # Page 1 shows nothing of the capture.
        text = page.locator("body").inner_text()
        assert nothing_chosen() and "google" not in text and "_ga" not in text and "_fbp" not in text
        page.click("button")
        assert "was there a cookie banner?" in page.locator(".problems").inner_text() and not (own / "seen.json").exists()
        page.check("input[name=banner][value=yes]")
        page.fill("textarea[name=controls]", "Accept\nReject")
        for name, value in (("reject", "first"), ("accept", "first"), ("closed.reject", "yes"), ("closed.accept", "yes")):
            page.select_option(f"select[name='{name}']", value)
        page.check("input[name=notice][value=yes]")
        page.check("input[name=odd][value=no]")
        page.click("button")
        # Page 2
        assert (own / "seen.json").exists() and "2. The result" in page.locator("h1").inner_text()
        assert nothing_chosen()
        page.click("button")
        problems = page.locator(".problems").inner_text()
        assert "is the cookie _fbp in your browser too?" in problems and "question 1 is open" in problems and not (own / "gate.json").exists()
        page.select_option("select[name^='cookie.']", "yes")
        for name, value in GOOD.items():
            page.check(f"input[name={name}][value={value}]")
        page.click("button")
        assert "the site passes" in page.locator("body").inner_text()
        browser.close()
    saved = json.loads((own / "gate.json").read_text(encoding="utf-8"))
    assert saved["passes"] is True and saved["silent_failure"] is False and saved["result"]["pair"]["same"]
    for _ in range(50):
        if messages:
            break
        threading.Event().wait(0.1)
    assert messages == ["saved: the site passes"]
    with pytest.raises(NotReady, match="finished"):
        serve_gate("gate-01", tmp_path, no_page)
    for step in ("look", "capture"):  # another visit could only change the result
        with pytest.raises(NotReady, match="finished"):
            capture_module.check_may_contact("gate-01", tmp_path, step)


# --- page 1 ---

@pytest.mark.parametrize("changes, why", [
    ({"banner": None}, "was there a cookie banner"), ({"controls": None}, "which buttons"), ({"reject": None}, "way to reject"),
    ({"accept": None}, "way to accept"), ({"closed.reject": None}, "close after Reject"), ({"closed.accept": None}, "close after Accept"),
    ({"notice": None}, "privacy page"), ({"odd": None}, "unusual"), ({"odd": "yes"}, "what was unusual"), ({"banner": "no"}, "is filled in"),
])
def test_an_open_question_is_never_a_no_on_page_1(tmp_path, changes, why):
    assert check_seen(form(SAW)) == []
    assert any(why in p for p in check_seen(form({**SAW, **changes})))
    own = site(tmp_path)
    saved, page = save_seen("gate-01", tmp_path, own, form({**SAW, **changes}))
    assert not saved and "Not saved yet" in page and not (own / "seen.json").exists()


def test_page_1_shows_nothing_of_the_capture(tmp_path):
    own = site(tmp_path)
    (own / "accept.har").unlink()
    page = save_seen("gate-01", tmp_path, own, form(SAW))[1]
    assert not (own / "seen.json").exists()  # nothing is locked while a file is missing
    assert "accept.har is missing" in page and "google" not in page and "_ga" not in page
    assert " checked" not in render_seen("gate-01", own, {}, []) and " selected" not in render_seen("gate-01", own, {}, [])


def test_the_instructions_ask_for_a_fresh_profile(tmp_path):
    page = render_seen("gate-01", tmp_path, {}, [])
    assert "a guest profile, or the “Gate” profile" in page and "Never your usual one" in page


def test_page_1_can_be_redone_until_the_result_is_open(tmp_path):
    own = site(tmp_path)
    later = tmp_path / "captures" / "2027-01-04T170000Z.json"
    second = later.read_bytes()
    later.unlink()  # no second capture yet, so page 2 cannot open
    with pytest.raises(NotReady, match="nothing to redo"):
        serve_gate("gate-01", tmp_path, no_page, redo="too early")
    before = locked(tmp_path, own)
    with pytest.raises(NotReady, match="give the reason"):
        serve_gate("gate-01", tmp_path, no_page, redo=" ")
    assert (own / "seen.json").exists()
    gate.redo_seen(own, "wrong file")
    archived = json.loads((own / "seen-1.json").read_text(encoding="utf-8"))
    assert {k: archived[k] for k in before} == before and archived["reason"] == "wrong file" and archived["redone_at"]
    assert not (own / "seen.json").exists() and own_folder(tmp_path) == own
    locked(tmp_path, own, banner="yes")
    gate.redo_seen(own, "again")
    assert len(gate.redone(own)) == 2
    later.write_bytes(second)
    saved, page = save_seen("gate-01", tmp_path, own, form(SAW))
    assert not saved and "2. The result" in page and (own / "opened.json").exists()
    kept = (own / "seen.json").read_bytes()
    with pytest.raises(NotReady, match="can no longer be redone"):
        serve_gate("gate-01", tmp_path, no_page, redo="I saw the result")
    assert (own / "seen.json").read_bytes() == kept and len(gate.redone(own)) == 2
    (own / "seen.json").unlink()  # also not by deleting the file
    with pytest.raises(NotReady, match="cannot be filled in again"):
        serve_gate("gate-01", tmp_path, no_page)
    assert "not saved" in save_seen("gate-01", tmp_path, own, form(SAW))[1] and not (own / "seen.json").exists()


def test_changed_files_say_whether_a_redo_is_still_possible(tmp_path):
    own = site(tmp_path)
    seen_before = locked(tmp_path, own)
    (own / "privacy.txt").write_text("Another text", encoding="utf-8")
    with pytest.raises(NotReady) as closed:  # locked() has opened page 2
        result_of(tmp_path, own, seen_before)
    (own / "opened.json").unlink()
    with pytest.raises(NotReady) as still_open:
        result_of(tmp_path, own, seen_before)
    assert "--redo" not in str(closed.value) and "--redo" in str(still_open.value)


def test_only_the_files_of_possible_visits_are_needed(tmp_path):
    own = site(tmp_path)
    for name in ("reject", "accept"):
        (own / f"{name}.har").unlink()
        (own / f"{name}-cookies.txt").unlink()
    (own / "privacy.txt").unlink()
    nothing = {"controls": None, "reject": None, "accept": None, "closed.reject": None, "closed.accept": None}
    assert list(locked(tmp_path, own, banner="no", notice="no", **nothing)["files"]) == ["before.har", "before-cookies.txt"]


def test_what_was_seen_is_locked(tmp_path):
    found, own = result(tmp_path)
    before = (own / "seen.json").read_bytes()
    assert save_seen("gate-01", tmp_path, own, form(SAW, banner="no"))[0] and (own / "seen.json").read_bytes() == before
    (own / "before-cookies.txt").write_text("_ga\n_fbp\n", encoding="utf-8")  # after the result was seen
    with pytest.raises(NotReady, match="files have changed"):
        result_of(tmp_path, own, json.loads(before))
    saved, message = save_result("gate-01", tmp_path, own, form(GOOD))
    assert "not saved" in message and not (own / "gate.json").exists()


def test_page_1_can_be_saved_before_the_second_capture(tmp_path):
    own = site(tmp_path)
    (tmp_path / "captures" / "2027-01-04T170000Z.json").unlink()
    saved, message = save_seen("gate-01", tmp_path, own, form(SAW))
    assert saved and "comes later" in message and "two captures" in message
    with pytest.raises(NotReady, match="two captures"):
        serve_gate("gate-01", tmp_path, no_page)


# --- Nick's files ---

@pytest.mark.parametrize("content, why", [
    ("not json", "not a network export"), ("{}", "not a network export"), (json.dumps(export()), "no request to this website"),
    (json.dumps(export("https://other.ca/")), "no request to this website"),
    (json.dumps(export("https://x.ca/", "https://a.b/", _error="net::ERR_BLOCKED_BY_CLIENT")), "extension")])
def test_an_export_that_cannot_be_used(tmp_path, content, why):
    (tmp_path / "before.har").write_text(content, encoding="utf-8")
    with pytest.raises(FileProblem, match=why):
        read_export(tmp_path / "before.har", SITE)
    with pytest.raises(FileProblem, match="missing"):
        read_export(tmp_path / "none.har", SITE)


@pytest.mark.parametrize("data, names", [
    (b"_ga\r\n\r\n _fbp \r\n_ga\r\n", ["_ga", "_fbp"]), (b"None\n", []), (b"\xef\xbb\xbfa=secret\nb\tsecret\t.x.ca", ["a", "b"]),
    ("_ga\n".encode("utf-16"), ["_ga"])])
def test_cookie_names_without_values(tmp_path, data, names):
    (tmp_path / "c.txt").write_bytes(data)
    assert read_cookie_names(tmp_path / "c.txt") == names


@pytest.mark.parametrize("data, why", [(b"", "empty"), (b" \n", "empty"), (b"{\\rtf1 x}", "not plain text"), (b"\xe9\xe8", "UTF-8")])
def test_a_text_file_that_cannot_be_used(tmp_path, data, why):
    (tmp_path / "c.txt").write_bytes(data)  # an empty list of cookies is an open question, not "none"
    with pytest.raises(FileProblem, match=why):
        read_text(tmp_path / "c.txt")


def test_no_values_and_no_full_addresses_are_kept(tmp_path):
    found, own = result(tmp_path)
    assert save_result("gate-01", tmp_path, own, form(GOOD, version=version_of(found)))[1] == "saved: the site passes"
    for kept in ("seen.json", "gate.json"):
        text = (own / kept).read_text(encoding="utf-8")
        assert "secretvalue" not in text and "visitor=77" not in text and "cid=123" not in text


# --- the comparison ---

def test_companies_in_three_groups(tmp_path):
    found, _ = result(tmp_path, lambda r: seen(r)["requests"].append(request("cdn.ours.example")),
                      files={"before.har": export("https://x.ca/", "https://www.google-analytics.com/a", "https://px.theirs.example/a")})
    assert groups(found) == {"both": ["google-analytics.com"], "capture": ["ours.example"], "browser": ["theirs.example"]}
    # Another subdomain of the same company is no difference; the site itself is no company.
    assert groups(found, "after_accept") == {"both": ["google-analytics.com"], "capture": [], "browser": []}
    page = render_result("gate-01", found, {}, [], "v")
    assert "only in your browser</td><td>px.theirs.example" in page and "only in the capture</td><td>cdn.ours.example" in page


def test_cookies_are_compared_and_the_rest_is_ticked_off(tmp_path):
    found, _ = result(tmp_path, lambda r: seen(r)["cookies"].extend([cookie("_ga_AB12"), cookie("_fbp")]),
                      files={"before-cookies.txt": "_ga\n_ga_ZZ99\nextra\n"})
    visit = found["browser"]["visits"]["before_choice"]
    assert {c["names"][0]: c["listed"] for c in visit["cookies"]} == {"_ga": True, "_ga_AB12": True, "_fbp": False}
    assert visit["cookies_browser"] == ["extra"] and [c["names"] for c in to_tick(found)] == [["_fbp"]]
    assert any("is the cookie _fbp" in p for p in check_answers(found, form(GOOD, explained="x")))
    assert check_answers(found, form(GOOD, explained="x", **{f"cookie.{to_tick(found)[0]['id']}": "no"})) == []


def test_buttons_are_compared_as_the_rubric_reads_them(tmp_path):
    found, _ = result(tmp_path, controls="ACCEPT\nSettings")
    assert {g: sorted(v) for g, v in found["browser"]["controls"].items()} == {"both": ["accept"], "capture": ["reject"], "browser": ["settings"]}


def test_privacy_text_in_groups():
    record = good_record()
    seen(record)["notice"]["blocks"] += [{"text": "Hidden part"}, {"text": "First point"}]
    seen(record)["notice"]["parts"] = [{"skipped": [{"text": "Home"}], "ignored": [{"text": "Rate this page"}], "left_over": []}]
    text = compare_text(record, "Home\nPRIVACY\nWe use your\u00a0name to reply.  We keep it for a year.\n\t• First point\nRate this page\nWe sell data.\n---")
    assert text["capture"] == ["Hidden part"] and text["browser"] == ["We sell data."] and text["aside"] == ["Home", "Rate this page"]
    assert len(text["both"]) == 3 and text["capture_has_page"] and text["browser_has_page"]
    assert compare_text(record, None)["browser_has_page"] is False


def test_a_visit_only_one_side_made_is_not_compared(tmp_path):
    found, _ = result(tmp_path, reject="none", **{"closed.reject": None})
    visit = found["browser"]["visits"]["after_reject"]
    assert (visit["capture"], visit["browser"], visit["domains"]) == ("made", "not made", None)
    assert "There is nothing to compare" in render_result("gate-01", found, {}, [], "v")
    assert any("explain" in p for p in check_answers(found, form(GOOD)))


def test_the_nearer_capture_is_compared(tmp_path):
    def second(r):
        seen(r)["cookies"].append(cookie("_fbp"))
    found, own = result(tmp_path, lambda r: None, second)
    assert found["compared_with"] == "2027-01-04T150000Z" and found["minutes_after_capture"] == 20 and found["pair"]["result"] == "different"
    later = export("https://x.ca/", when="2027-01-04T11:50:00-05:00")
    for name in ("seen.json", "opened.json"):
        (own / name).unlink()
    found, _ = result(tmp_path, lambda r: None, second, files={"before.har": later})
    assert found["compared_with"] == "2027-01-04T170000Z" and found["minutes_after_capture"] == -10


def test_captures_that_are_no_pair_give_no_result(tmp_path):
    own = site(tmp_path)
    path = tmp_path / "captures" / "2027-01-04T170000Z.json"
    write_json(path, {**json.loads(path.read_text(encoding="utf-8")), "captured_at": "2027-01-04T15:30:00+00:00"})
    with pytest.raises(NotReady, match="less than one hour"):
        result_of(tmp_path, own, locked(tmp_path, own))


def test_an_export_of_another_day_is_refused(tmp_path):
    own = site(tmp_path)
    write_json(own / "before.har", export("https://x.ca/", when="2027-01-02T15:20:00Z"))
    with pytest.raises(NotReady, match="another day"):
        result_of(tmp_path, own, locked(tmp_path, own))


# --- the three questions ---

def unsettled(r):
    seen(r)["settling"][0]["settled"] = False


def extra(r):  # a small difference: nobody knows this cookie
    seen(r)["cookies"].append(cookie("colour"))


def tracker(r):
    seen(r)["cookies"].append(cookie("_ga_X1"))


def other_button(r):
    for where in (r["banner"], r["sheet"]["banner"]):
        where["controls"][1]["label"] = "Refuse"


TOUCHES = "the changed text touches R1"
SMALL = {"second_text": "harmless"}


def answered(found, answers):
    answers = dict(answers)
    touches = answers.pop(TOUCHES, None)
    given = {**GOOD, "explained": "seen", **{f"cookie.{c['id']}": "yes" for c in to_tick(found)}, **answers}
    if touches:
        given |= {r1_field(d): touches for d in found["pair"]["differences"]}
    return form(given)


@pytest.mark.parametrize("change, second, answers, why", [
    (None, None, {"missed": None}, "question 1 is open"), (None, None, {"second": None}, "question 2 is open"),
    (None, None, {"marked": None}, "question 3 is open"),
    (None, None, {"missed": "yes", "marked": "wrongly"}, "what was missed"),
    (None, None, {"missed_text": "a cookie"}, "something is described"),
    (None, None, {"missed": "yes", "missed_text": "a cookie"}, "not rightly marked complete"),
    (None, None, {"marked": "incomplete"}, "marked this capture as complete"),
    (unsettled, None, {}, "marked this capture as incomplete"),
    (unsettled, None, {"marked": "incomplete"}, "cannot give the same picture"),
    (None, unsettled, {}, "cannot give the same picture"), (None, unsettled, {"second": "website"}, "cannot give the same picture"),
    (None, None, {"second": "website"}, "do not differ"),
    (None, extra, {}, "explain the differences between the two captures"),
    (None, extra, {"second": "website"}, "explain the differences between the two captures"),
    (None, tracker, SMALL, "can never pass with an explanation"), (None, other_button, SMALL, "can never pass with an explanation"),
    (None, text_changed, {**SMALL, TOUCHES: "yes"}, "can never pass with an explanation"),
    (None, text_changed, SMALL, "does each changed passage"),
    (None, text_changed, {"second": "no"}, "does each changed passage"),
])
def test_answers_that_are_open_or_contradict(tmp_path, change, second, answers, why):
    found, own = result(tmp_path, change, second or (lambda r: None) if change is None else change)
    given = answered(found, answers)
    assert any(why in p for p in check_answers(found, given)), check_answers(found, given)
    saved, page = save_result("gate-01", tmp_path, own, {**given, "version": [version_of(found)]})
    assert not saved and "Not saved yet" in page and not (own / "gate.json").exists()


@pytest.mark.parametrize("change, second, answers, passes, silent, words", [
    (None, None, {}, True, False, "passes"),
    (None, extra, SMALL, True, False, "passes"),
    (None, text_changed, {**SMALL, TOUCHES: "no"}, True, False, "passes"),
    # The ordinary browser varies too: that rule stays, also for a tracker.
    (None, tracker, {"second": "website", "second_text": "a rotating banner"}, True, False, "passes"),
    (None, tracker, {"second": "no"}, False, False, "same picture"),
    (None, None, {"missed": "yes", "missed_text": "a tracker", "marked": "wrongly"}, False, True, "SILENT FAILURE"),
    (None, None, {"marked": "wrongly"}, False, False, "but wrongly"),
    (unsettled, unsettled, {"second": "no", "marked": "incomplete"}, False, False, "open failure"),
    (unsettled, unsettled, {"missed": "yes", "missed_text": "x", "second": "no", "marked": "incomplete"}, False, False, "open failure"),
])
def test_when_a_site_passes(tmp_path, change, second, answers, passes, silent, words):
    found, own = result(tmp_path, change or (lambda r: None), second)
    given = answered(found, answers)
    saved, message = save_result("gate-01", tmp_path, own, {**given, "version": [version_of(found)]})
    assert saved and words in message, message
    kept = json.loads((own / "gate.json").read_text(encoding="utf-8"))
    assert (kept["passes"], kept["silent_failure"]) == (passes, silent) == (outcome(found, given)["passes"], silent)
    # Only a small difference that Nick explained counts as one.
    assert kept["by_explanation"] is (answers.get("second_text") == "harmless")
    if "second_text" in answers:
        assert kept["answers"]["second_text"] == [answers["second_text"]]
    assert "x.ca" not in message


def test_an_explanation_never_lets_a_tracker_pass(tmp_path):
    """Also not if the answers reach the rule without the check before it."""
    found, _ = result(tmp_path, lambda r: None, tracker)
    assert not outcome(found, answered(found, SMALL))["passes"]
    page = render_result("gate-01", found, {}, [], "v")
    assert "no, never" in page and "Touches one of them?" not in page


def test_changed_text_is_asked_about(tmp_path):
    found, _ = result(tmp_path, lambda r: None, text_changed)
    page = render_result("gate-01", found, {}, [], "v")
    assert "Touches one of them?" in page and " selected" not in page
    assert len({r1_field(d) for d in found["pair"]["differences"]}) == 2


def test_an_answer_to_an_older_result_is_refused(tmp_path):
    found, own = result(tmp_path)
    for version in ("old", None):
        saved, page = save_result("gate-01", tmp_path, own, form(GOOD, version=version))
        assert not saved and "has changed since" in page


def test_text_from_outside_is_shown_as_text(tmp_path):
    def change(r):
        seen(r)["cookies"].append(cookie("<script>c</script>"))
        seen(r)["notice"]["blocks"].append({"kind": "paragraph", "level": None, "text": "<script>t</script>", "part": 1})
        r["banner"]["controls"][0]["label"] = r["sheet"]["banner"]["controls"][0]["label"] = "<script>b</script>"
    page = render_result("gate-01", result(tmp_path, change)[0], {}, [], "v")
    assert "<script" not in page and page.count("&lt;script&gt;") >= 3
    assert " checked" not in page and " selected" not in page


# --- folders and the command ---

def test_folder_of_a_visit(tmp_path, monkeypatch):
    assert own_folder(tmp_path).name == DAY and (tmp_path / "browser" / DAY).is_dir()
    own = site(tmp_path)
    locked(tmp_path, own)
    monkeypatch.setattr(gate, "_today", lambda: "2027-01-09")
    assert own_folder(tmp_path) == own  # begun, and its two captures exist
    (tmp_path / "captures" / "2027-01-04T170000Z.json").unlink()
    assert own_folder(tmp_path).name == "2027-01-09"  # that day can never be finished


def test_the_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(capture_module, "folder_of", lambda name: tmp_path)
    monkeypatch.setattr(gate, "serve_gate", lambda name, folder, redo: f"{name} served, {redo}")
    assert main(["gate", "gate-11"]) == 0 and "gate-11 served, None" in capsys.readouterr().out
    assert main(["gate", "gate-11", "--redo", "wrong file"]) == 0 and "gate-11 served, wrong file" in capsys.readouterr().out
    monkeypatch.undo()
    write_json(tmp_path / "missing.json", {})
    with pytest.raises(NotReady, match="missing"):
        serve_gate("gate-01", tmp_path, no_page)
