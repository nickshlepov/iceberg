"""How often a website may be contacted (src/real/attempts.py), what counts as a
failure on our side, which reasons make a site missing, and Nick's later answers on
a capture that exists. Mostly records written by hand; the tests that end Chrome use
local pages only.
"""
import copy
import json
import os
import signal
import sys
import types

import pytest

from src.real import attempts
from src.real import capture as capture_module
from src.real.capture import NotReady, capture_site, main, write_json
from src.real.complete import BEFORE, judge
from src.real.notice import answerable, decide, open_points
from src.real.visit import VisitRefused
from tests.test_real_complete import build_town, confirm, good_record, look_entry, options, web  # noqa: F401

TODAY = "2027-01-09"


@pytest.fixture(autouse=True)
def on_that_day(monkeypatch):
    monkeypatch.setattr(capture_module, "_today", lambda: TODAY)


# --- records written by hand ---

def capture(day, *changes, hour=10):
    record = copy.deepcopy(good_record())
    record.update(day=day, captured_at=f"{day}T{hour}:00:00+00:00", own_failure=None)
    for change in changes:
        change(record)
    record["verdict"] = judge(record)
    return record


def seen(r, visit=BEFORE):
    return r["visits"][visit]["record"]


def unsettled(r):
    seen(r)["settling"][0]["settled"] = False


def blocked(r):
    seen(r)["blocks"] = [{"page": "https://x.ca/", "sign": "HTTP 403"}]


def changed(r):
    seen(r)["banner_checks"] = [{"when": "before the scroll", "as_confirmed": False, "changed": True}]


def crashed(r):
    """Chrome crashed in the last visit: whatever that visit lacks is no fault of the website."""
    r["visits"]["after_accept"].update(own_failure="browser")
    seen(r, "after_accept").update(pages=[], banner_checks=[], choice=None, settling=[], problems=["Chrome crashed during the visit"])


def slept(r):
    r["visits"]["after_accept"].update(own_failure="sleep", clock_gap_seconds=400.0)


def script_failed(r):
    seen(r)["not_loaded"] = [{"address": "https://y.ca/a.js"}]


def look(day, **more):
    return look_entry(day, **more)


def lost(day, own=None):
    return look(day, reached_sheet=False, problem="x", own_failure=own)


def stand(looks=(), captures=(), pair=False, today=TODAY):
    return attempts.stand(list(looks), list(captures), pair, today)


def days(now):
    return [d["result"] for d in now["days"].values()]


# --- what a day comes to ---

@pytest.mark.parametrize("changes, result, own", [
    ([], "complete", None), ([unsettled], "failed", None), ([blocked], "failed", None), ([changed], "failed", None),
    ([crashed], "own failure", "browser"), ([slept], "own failure", "sleep"),
    # What the website did counts more than what happened to us.
    ([crashed, blocked], "failed", None), ([crashed, changed], "failed", None), ([crashed, unsettled], "failed", None), ([slept, unsettled], "failed", None),
    ([crashed, lambda r: r["problems"].append("stopped: KeyboardInterrupt")], "failed", None),
    ([crashed, lambda r: seen(r, "after_reject")["problems"].append("the page crashed")], "failed", None),
    ([lambda r: r.update(finished=False)], "failed", None),  # cut off, and nobody knows why
    ([lambda r: r.update(finished=False, own_failure="program")], "own failure", "program"),
    ([script_failed], "waiting", None), ([script_failed, unsettled], "failed", None),
    ([script_failed, lambda r: r["sheet"].update(other_failures=["https://y.ca/a.js"])], "failed", None),  # answered: it loads in his browser
])
def test_what_a_capture_comes_to(changes, result, own):
    record = capture("2027-01-04", *changes)
    assert attempts.result_of_capture(record) == result
    assert attempts.own_failure_of_capture(record) == own


def test_robots_that_forbids_or_fails_is_never_our_failure():
    for change in ({"result": "not readable", "status": 503}, {"allows": {"https://x.ca/": False}}):
        record = capture("2027-01-04", lambda r: (r["robots"][0].update(change), r.update(visits={}, finished=False, own_failure="program")))
        assert attempts.own_failure_of_capture(record) is None
    silent = capture("2027-01-04", lambda r: (r["robots"][0].update(result="not readable", status=None), r.update(visits={}, own_failure="browser")))
    assert attempts.own_failure_of_capture(silent) == "browser"  # no answer at all, because Chrome crashed


@pytest.mark.parametrize("looks, captures, results, attempted, failed, contacts, used_up", [
    ([], [], [], 0, 0, 0, False),
    ([lost("2027-01-01"), lost("2027-01-02")], [], ["failed"] * 2, 2, 2, 2, False),
    ([lost("2027-01-01"), lost("2027-01-02"), lost("2027-01-03")], [], ["failed"] * 3, 3, 3, 3, True),
    # A day with a look alone is a day of contact; once it is over, it was a failed attempt.
    ([look("2027-01-01"), look("2027-01-02"), look("2027-01-03")], [], ["unfinished"] * 3, 3, 3, 3, True),
    ([look("2027-01-01"), look("2027-01-02"), look(TODAY)], [], ["unfinished"] * 3, 3, 2, 3, False),
    # A failure on our side does not count as an attempt, but as a day of contact.
    ([lost("2027-01-01", "browser"), lost("2027-01-02"), lost("2027-01-03"), lost("2027-01-04", "sleep")], [], ["own failure", "failed", "failed", "own failure"], 2, 2, 4, False),
    ([lost(f"2027-01-0{n}", "browser") for n in range(1, 6)], [], ["own failure"] * 5, 0, 0, 5, True),
    ([*(lost(f"2027-01-0{n}", "browser") for n in range(1, 5)), lost(TODAY, "browser")], [], ["own failure"] * 5, 0, 0, 5, False),  # today may be tried again
    ([lost("2027-01-01", "browser"), lost("2027-01-01")], [], ["failed"], 1, 1, 1, False),  # the same day, and not only our side
    ([look("2027-01-01", contact=False, reached_sheet=False)], [], [], 0, 0, 0, False),  # Chrome did not start
    ([look("2027-01-01")], [capture("2027-01-01", unsettled)], ["failed"], 1, 1, 1, False),
    ([look("2027-01-01")], [capture("2027-01-01", crashed)], ["own failure"], 0, 0, 1, False),
    ([look("2027-01-01")], [capture("2027-01-01", crashed), capture("2027-01-01", hour=12)], ["complete"], 1, 0, 1, False),
    ([lost("2027-01-01"), lost("2027-01-02"), look("2027-01-03")], [capture("2027-01-03", script_failed)], ["failed", "failed", "waiting"], 3, 2, 3, False),
    ([lost("2027-01-01"), lost("2027-01-02"), look("2027-01-03"), lost("2027-01-04"), lost("2027-01-05")], [capture("2027-01-03")],
     ["failed", "failed", "complete", "failed", "failed"], 5, 4, 5, False),  # captured: never missing afterwards
])
def test_days_are_counted_by_themselves(looks, captures, results, attempted, failed, contacts, used_up):
    now = stand(looks, captures)
    assert days(now) == results
    assert (now["attempts"], now["failed"], now["contact_days"], now["used_up"]) == (attempted, failed, contacts, used_up)


def test_the_gate_needs_a_complete_pair():
    one, two, soon = capture("2027-01-01"), capture("2027-01-01", hour=12), capture("2027-01-01", hour=10)
    first = [look("2027-01-01")]
    assert days(stand(first, [one])) == ["complete"] and days(stand(first, [one], pair=True)) == ["unfinished"]
    assert days(stand(first, [one, two], pair=True)) == ["complete"]
    assert days(stand(first, [one, soon], pair=True)) == ["unfinished"]  # less than an hour apart
    assert days(stand(first, [one, capture("2027-01-02", hour=12)], pair=True)) == ["unfinished"] * 2  # not the same day
    assert days(stand(first, [one, capture("2027-01-01", unsettled, hour=12)], pair=True)) == ["failed"]
    alone = [look(f"2027-01-0{n}") for n in (1, 2, 3)]
    assert stand(alone, [capture(f"2027-01-0{n}") for n in (1, 2, 3)], pair=True)["used_up"]
    assert stand([lost("2027-01-01"), lost("2027-01-02", "sleep"), look("2027-01-03")],
                 [capture("2027-01-03"), capture("2027-01-03", hour=12)], pair=True)["needed"] == 2


def test_an_alternating_banner_needs_two_changes():
    def after(*kinds):
        names = ["2027-01-01", "2027-01-02", "2027-01-03"]
        return stand([look(d) for d in names], [capture(d, k) for d, k in zip(names, kinds)])
    assert after(changed, blocked, changed)["alternates"] and after(changed, blocked, changed)["used_up"]
    assert not after(changed, blocked, unsettled)["alternates"]

    def blocked_at_once(r):  # the banner was never looked at, so nobody knows whether it changed
        blocked(r)
        seen(r)["banner_checks"] = []
    assert not after(changed, blocked_at_once, blocked_at_once)["alternates"]

    def in_a_later_visit(r):
        seen(r, "after_reject")["banner_checks"][0].update(as_confirmed=False, changed=True)
    assert after(in_a_later_visit, changed, blocked)["alternates"]


@pytest.mark.parametrize("looks, captures, step, why", [
    ([], [], "look", None), ([lost("2027-01-01")], [], "look", None), ([look("2027-01-01")], [], "look", None),
    ([look(TODAY)], [], "look", "one look per attempt day"), ([look(TODAY)], [], "capture", None),
    ([lost(TODAY)], [], "look", "another day"), ([lost(TODAY, "browser")], [], "look", None),
    ([look(TODAY)], [capture(TODAY, blocked)], "capture", "another day"), ([look(TODAY)], [capture(TODAY, crashed)], "capture", None),
    ([look(TODAY)], [capture(TODAY, script_failed)], "capture", "waits for your answers"),
    ([look("2027-01-01")], [capture("2027-01-01", script_failed)], "look", "waits for your answers"),
    ([look(TODAY)], [capture(TODAY)], "capture", None),  # the second of a pair
    ([look(f"2027-01-0{n}") for n in range(1, 6)], [capture("2027-01-01")], "look", "contacted on 5 days"),
    ([look(f"2027-01-0{n}") for n in range(1, 5)] + [look(TODAY)], [capture("2027-01-01")], "capture", None),
])
def test_when_the_site_may_be_contacted(looks, captures, step, why):
    found = attempts.why_not(stand(looks, captures), step, TODAY)
    assert (found is None) if why is None else (why in found)


def test_the_list_of_our_failures_is_fixed():
    assert set(attempts.OWN_FAILURES) == {"browser", "program", "sleep", "cleanup"} and (attempts.ATTEMPTS, attempts.CONTACT_DAYS) == (3, 5)
    visit = {"ended": None, "problems": [], "profile_deleted": True}
    assert attempts.cause(visit, 1.0) is None and attempts.cause(visit, -400.0) == "sleep"
    assert attempts.cause({**visit, "profile_deleted": False}, 0) == "cleanup"
    assert attempts.cause({**visit, "problems": ["browser did not close properly: X"]}, 0) == "cleanup"
    assert attempts.cause({**visit, "problems": ["the page crashed"]}, 0) is None  # one page: perhaps the website's doing
    assert attempts.cause({**visit, "ended": "crashed"}, 0) == "browser"
    assert attempts.cause({**visit, "ended": "closed", "profile_deleted": False}, 400.0) is None  # closed by hand


# --- Chrome really ends ---

def end_chrome(visit, how):
    """how: "crash" kills the process, "by hand" is what closing the window does."""
    session = visit._context.browser.new_browser_cdp_session()
    if how == "by hand":
        session.send("Browser.close")
    else:
        pid = next(p["id"] for p in session.send("SystemInfo.getProcessInfo")["processInfo"] if p["type"] == "browser")
        os.kill(pid, signal.SIGTERM if sys.platform == "win32" else signal.SIGKILL)  # on Windows SIGTERM ends it at once, too


@pytest.mark.parametrize("how, ended, result", [("crash", "crashed", "own failure"), ("by hand", "closed", "failed")])
def test_a_crash_is_told_from_a_window_closed_by_hand(web, tmp_path, monkeypatch, how, ended, result):  # noqa: F811
    build_town(web)
    confirm(web, tmp_path)

    def choose(visit, *args):
        end_chrome(visit, how)
        visit.page.wait_for_timeout(3000)  # notices it
    monkeypatch.setattr(capture_module, "choose", choose)
    _, record = capture_site("practice-01", tmp_path, pause=0, **options())
    assert record["visits"]["after_reject"]["record"]["ended"] == ended and not record["verdict"]["whole"]["complete"]
    assert attempts.result_of_capture(record) == result
    if result == "failed":
        with pytest.raises(NotReady, match="another day"):
            capture_module.check_ready("practice-01", tmp_path)
    else:
        assert capture_module.check_ready("practice-01", tmp_path)  # may be repeated today


@pytest.mark.parametrize("error, own", [(ZeroDivisionError, "program"), (KeyboardInterrupt, None), (VisitRefused, "program")])
def test_who_stopped_a_capture(web, tmp_path, monkeypatch, error, own):  # noqa: F811
    build_town(web)
    confirm(web, tmp_path)

    def stop(*args):
        raise error
    monkeypatch.setattr(capture_module, "choose", stop)
    with pytest.raises(error):
        capture_site("practice-01", tmp_path, pause=0, **options())
    _, record = capture_module.last_capture(tmp_path)
    assert attempts.own_failure_of_capture(record) == own


@pytest.mark.parametrize("error, own", [(ZeroDivisionError, "program"), (KeyboardInterrupt, None)])
def test_who_stopped_a_look(web, tmp_path, monkeypatch, error, own):  # noqa: F811
    build_town(web)
    (tmp_path / "address.txt").write_text(web.url(), encoding="utf-8")

    def stop(*args):
        raise error
    monkeypatch.setattr(capture_module, "observe", stop)
    with pytest.raises(error):
        capture_module.look_site("practice-01", tmp_path, pause=0, **options())
    entry, = capture_module.read_looks(tmp_path)
    assert (entry["contact"], entry["reached_sheet"], entry["own_failure"]) == (True, False, own)


def test_a_block_stays_a_block_after_a_crash():
    look = {"robots": [{"status": 200, "result": "rules"}], "blocked": False, "robots_forbids": False, "home_status": None}
    assert attempts.own_failure_of_look("browser", look) == "browser"
    for answer in ({"blocked": True}, {"robots_forbids": True}, {"home_status": 500}, {"robots": [{"status": 503, "result": "not readable"}]}):
        assert attempts.own_failure_of_look("browser", {**look, **answer}) is None


# --- reasons for a missing site ---

def prepared(tmp_path, monkeypatch, looks=(), captures=()):
    monkeypatch.setattr(capture_module, "folder_of", lambda site: tmp_path / site)
    folder = tmp_path / "gate-11"
    write_json(folder / "looks.json", {"looks": list(looks)})
    for i, record in enumerate(captures):
        write_json(folder / "captures" / f"{i}.json", record)
    return folder


def forbidden(r):
    r["robots"][0]["allows"] = {"https://x.ca/": False}


@pytest.mark.parametrize("looks, captures, arguments, why", [
    ([], [], [], "one of these reasons"), ([], [], ["--reason", "blocked on three days"], "one of these reasons"),
    ([lost("2027-01-01")], [], ["--reason", "attempts-used-up"], "one of these reasons"),  # only the program sets these
    ([lost("2027-01-01")], [], ["--reason", "banner-alternates"], "one of these reasons"),
    ([], [], ["--reason", "no-website"], None),
    ([look("2027-01-01")], [], ["--reason", "no-website"], "please explain"), ([look("2027-01-01")], [], ["--reason", "no-website", "--note", "the county's"], None),
    ([], [], ["--reason", "cannot-open"], "make a look first"), ([look("2027-01-01")], [], ["--reason", "cannot-open"], "has got through"),
    ([lost("2027-01-01")], [], ["--reason", "cannot-open"], None),
    ([lost("2027-01-01")], [], ["--reason", "robots"], "did not forbid"), ([look("2027-01-01", robots_forbids=True)], [], ["--reason", "robots"], None),
    ([look("2027-01-01", stamp="2027-01-01T090000Z")], [capture("2027-01-01", forbidden)], ["--reason", "robots"], None),
    ([look("2027-01-01")], [capture("2027-01-01")], ["--reason", "no-website", "--note", "x"], "complete capture"),
])
def test_only_listed_reasons_and_only_if_they_fit(tmp_path, monkeypatch, capsys, looks, captures, arguments, why):
    folder = prepared(tmp_path, monkeypatch, looks, captures)
    assert main(["missing", "gate-12", "--reason", "no-website"]) == 1 and "no folder" in capsys.readouterr().out  # a mistyped name
    assert main(["missing", "gate-11", *arguments]) == (1 if why else 0)
    printed = capsys.readouterr().out
    if why:
        assert why in printed and not (folder / "missing.json").exists()
    else:
        kept = json.loads((folder / "missing.json").read_text(encoding="utf-8"))
        assert kept["reason"] == arguments[1] and kept["by"] == "Nick" and kept["note"] == "".join(arguments[3:])
        assert main(["missing", "gate-11", "--reason", "no-website"]) == 1  # once only
        for step in ("look", "capture"):  # its attempts are not used up, and still it is not visited again
            with pytest.raises(NotReady, match="recorded as missing; it is not visited again"):
                capture_module.check_may_contact("gate-11", folder, step)


@pytest.mark.parametrize("last, reason", [(blocked, "attempts-used-up"), (changed, "banner-alternates")])
def test_the_program_closes_a_site_itself(tmp_path, monkeypatch, last, reason):
    names = ("2027-01-01", "2027-01-02", "2027-01-03")
    folder = prepared(tmp_path, monkeypatch, [look(d) for d in names], [capture(d, c) for d, c in zip(names, (changed, unsettled, last))])
    with pytest.raises(NotReady, match="used up"):
        capture_module.check_may_contact("gate-11", folder, "look")
    assert json.loads((folder / "missing.json").read_text(encoding="utf-8"))["reason"] == reason


# --- Nick's later answers on the notice of a capture ---

def part(**more):
    place = {"kind": "paragraph", "level": None}
    return {"number": 1, "address": "https://x.ca/p", "source": "page", "reasons": ["2 passage(s) of text left over", "1 link(s) that may lead to a further part are undecided"],
            "left_over": [{"place": "hidden", "text": "We sell data."}, {"place": "frame", "text": "A map"}],
            "left_over_at": [{"at": 1, **place}, {"at": 2, **place}], "ignored": [], "not_found": [],
            "undecided": [{"address": "https://x.ca/p/more", "label": "More"}], **more}


def block(text, number=1):
    return {"kind": "paragraph", "level": None, "text": text, "part": number}


LONG = "We collect your name and your address to answer your request, and we keep both of them for two years. " * 3
NOTICE = {"result": "incomplete", "reasons": [f"part 1: {r}" for r in part()["reasons"]], "parts": [part()], "blocks": [block(LONG), block("End")]}


def sheet(ignore=(), belongs=(), declined=("https://x.ca/p/more",), **more):
    return {"present": True, "declined": list(declined), "parts": [{"address": "https://x.ca/p", "ignore": list(ignore), "belongs": list(belongs)}], **more}


def test_later_answers_put_the_text_in_its_place():
    before = copy.deepcopy(NOTICE)
    new = decide(NOTICE, sheet(["A map"], ["We sell data."]))
    assert new["result"] == "read" and new["reasons"] == [] and NOTICE == before
    assert [b["text"] for b in new["blocks"]] == [LONG, "We sell data.", "End"] and all(b["part"] == 1 for b in new["blocks"])
    assert [p["text"] for p in new["parts"][0]["ignored"]] == ["A map"]
    # In two steps it comes to the same.
    half = decide(NOTICE, sheet(["A map"], [], []))
    assert half["result"] == "incomplete" and len(half["reasons"]) == 2
    assert decide(half, sheet(["A map"], ["We sell data."]))["blocks"] == new["blocks"]


@pytest.mark.parametrize("notice, answers, why", [
    (NOTICE, sheet(["A map"]), "1 passage(s) of text left over"), (NOTICE, sheet(["We sell data."], ["A map"]), "left over"),  # a frame was not read
    (NOTICE, sheet(["A map"], ["We sell data."], []), "undecided"), (NOTICE, sheet(["A map", "We sell data."], ["Gone"]), "not on the page"),
    (NOTICE, {**sheet(["A map"], ["We sell data."], []), "parts": [*sheet(["A map"], ["We sell data."])["parts"], {"address": "https://x.ca/p/more"}]}, "has not been read"),
    ({**NOTICE, "parts": [part(reasons=["did not settle"])]}, sheet(["A map"], ["We sell data."]), "did not settle"),
    ({**NOTICE, "reasons": ["browser error: x"]}, sheet(["A map"], ["We sell data."]), "browser error"),
    ({**NOTICE, "blocks": [block("Short")]}, sheet(["A map"], ["We sell data."]), "very little text"),
])
def test_what_an_answer_cannot_settle_stays_open(notice, answers, why):
    new = decide(notice, answers)
    assert new["result"] == "incomplete" and any(why in r for r in new["reasons"]), new["reasons"]


def test_short_pdf_and_no_page_can_be_settled_later(tmp_path):
    short = {**NOTICE, "blocks": [block("Short")]}
    assert decide(short, sheet(["A map"], ["We sell data."], short=True))["result"] == "read"
    (tmp_path / "part-1.txt").write_text(LONG + "\n\nEnd", encoding="utf-8")
    pdf = {"result": "incomplete", "reasons": ["part 1: is a PDF; its text has to be copied into a file"], "blocks": [],
           "parts": [{"number": 1, "address": "https://x.ca/p", "source": "page", "reasons": ["is a PDF; its text has to be copied into a file"], "left_over": []}]}
    assert answerable(pdf) and open_points(pdf, answered=True) and decide(pdf, sheet())["result"] == "incomplete"
    answers = {"present": True, "declined": [], "parts": [{"address": "https://x.ca/p", "pdf_text_file": str(tmp_path / "part-1.txt")}]}
    assert decide(pdf, answers)["result"] == "read" and len(decide(pdf, answers)["blocks"]) == 2
    link = {"address": "https://x.ca/foi", "label": "FOI", "about": "access to information"}
    none = {"result": "incomplete", "reasons": ["no privacy page is confirmed, but there is a link 'FOI'"], "parts": [], "blocks": [], "proposed": [link]}
    assert decide(none, {"present": False, "parts": [], "declined": []})["reasons"] == none["reasons"] and answerable(none)
    assert decide(none, {"present": False, "parts": [], "declined": ["https://x.ca/foi"]})["result"] == "no privacy page"


def test_what_waits_for_an_answer():
    def notice(*reasons):
        return {"reasons": [f"part 1: {r}" for r in reasons]}
    assert answerable(notice("2 passage(s) of text left over", "has no text")) and not answerable(notice("has no text"))
    assert not answerable(notice("2 passage(s) of text left over", "did not load"))
    assert open_points({"reasons": ["the notice has very little text"]}, answered=False) and not open_points({"reasons": ["the notice has very little text"]}, answered=True)


def test_a_page_added_later_may_still_be_read_on_the_same_day(tmp_path):
    def unread(r):
        seen(r)["notice"].update(result="incomplete", reasons=["a page that was confirmed later has not been read in this capture"])
    now = stand([look(TODAY)], [capture(TODAY, unread)])
    assert days(now) == ["unfinished"] and attempts.why_not(now, "capture", TODAY) is None


def test_answers_go_only_to_captures_of_the_same_look(tmp_path):
    def of(stamp):
        return capture("2027-01-04", script_failed, lambda r: r["sheet"].update(look=stamp, other_failures=[]),
                       lambda r: seen(r)["notice"].update(parts=[{"number": 1, "address": "https://x.ca/privacy", "source": "page", "reasons": [], "left_over": []}]),
                       lambda r: seen(r)["notice"]["blocks"].append(block(LONG)))
    for name, stamp in (("a", "L0"), ("b", "L1"), ("c", "L1")):
        write_json(tmp_path / "captures" / f"{name}.json", of(stamp))
    fake = types.SimpleNamespace(url=lambda path="/": "https://x.ca" + path)
    confirm(fake, tmp_path, known_failures=["https://y.ca/a.js"], other_failures=[])
    told = capture_module.answer_captures("practice-01", tmp_path, json.loads((tmp_path / "sheet.json").read_text(encoding="utf-8")))
    assert told == ["the capture b is now COMPLETE", "the capture c is now COMPLETE"]  # both of a pair
    assert [r["verdict"]["whole"]["complete"] for r in capture_module.read_captures(tmp_path)] == [False, True, True]
