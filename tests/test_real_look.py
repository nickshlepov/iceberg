"""The look, the look sheet and the commands (src/real/capture.py and sheets.py),
on local pages only. Uses the local web of test_real_visit.py.
"""
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest
from playwright.sync_api import sync_playwright

from src.real import bundle as bundle_module
from src.real import capture as capture_module
from src.real import sheets
from src.real.capture import PAUSE_SECONDS, NotReady, folder_of, look_site, main, stand_of, what_to_answer, write_json
from src.real.notice import _key
from src.real.sheets import _id, build_sheet, earlier_answers, questions, render, save, serve, version_of
from src.real.visit import Limits
from tests.test_real_banner import WORDS, box, button
from tests.test_real_complete import (BANNER, FOOTER, build_town, look_entry, options, run, script_missing, similar_domain,  # noqa: F401
                                      text_left_over, web)
from tests.test_real_notice import CHARSET
from tests.test_real_visit import TOWN, TRACKER, WIDGET, windowless


def address(web, folder):  # noqa: F811
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "address.txt").write_text(web.url(), encoding="utf-8")


def look(folder, **more):
    return look_site("practice-01", folder, pause=0, **options(), **more)


def asked_of(folder):
    points = what_to_answer(folder)
    sheet = json.loads((folder / "sheet.json").read_text(encoding="utf-8")) if (folder / "sheet.json").exists() else {}
    return questions(points, sheet), points


def role(address):
    return f"role.{_id(_key(address))}"


def answer(folder, **fields):
    """Submit the sheet. Field names as on the page; "." is written "__"."""
    asked, _ = asked_of(folder)
    form = {k.replace("__", "."): v if isinstance(v, list) else [v] for k, v in fields.items()}
    return save("practice-01", folder, {"version": [version_of(asked)], **form})


# --- the look ---

def test_look_sheet_capture_and_bundle(web, tmp_path, monkeypatch):  # noqa: F811
    """The whole way for an ordinary site, the sheet filled in by a browser."""
    build_town(web)
    address(web, tmp_path)
    found = look(tmp_path)
    assert found["problem"] is None and found["notes"] == [] and found["system"]["name"]
    assert [[c["label"] for c in b["controls"]] for b in found["banners"]] == [["Accept", "Reject"]]
    assert found["notice"]["result"] == "read" and found["failures"] == found["undecided"] == []
    for name in ("look-page.png", "look-banner-0.png"):
        assert (tmp_path / name).read_bytes().startswith(b"\x89PNG")
    with pytest.raises(NotReady, match="not confirmed"):
        run(tmp_path)

    opened, answered, messages = threading.Event(), [], []

    def open_page(url):
        answered.append(url)
        opened.set()
    server = threading.Thread(target=lambda: messages.append(serve("practice-01", tmp_path, open_page)), daemon=True)
    server.start()
    assert opened.wait(10)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=windowless())
        page = browser.new_page()
        page.goto(answered[0])
        assert page.locator("input:checked").count() == 0  # nothing is chosen in advance
        assert all(s.input_value() == "" for s in page.locator("select").all())
        page.click("button")
        assert "is there a cookie banner?" in page.locator(".problems").inner_text()
        assert not (tmp_path / "sheet.json").exists()
        page.check("input[name=banner][value=b0]")
        page.select_option("select[name=reject]", "b0:1")
        page.select_option("select[name=accept]", "b0:0")
        page.check("input[name=notice][value=yes]")
        page.select_option(f"select[name='{role(web.url(path='/privacy'))}']", "1")
        page.click("button")
        assert "next: capture" in page.locator("body").inner_text()
        browser.close()
    server.join(10)
    assert messages == ["confirmed; next: capture"]
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(answered[0], timeout=3)  # the page is gone

    record = run(tmp_path)
    assert record["verdict"]["whole"]["complete"], record["verdict"]
    assert bundle_module.build(tmp_path, {"cookies": [], "domains": []}, test=True)[0].is_dir()


OPTIONS = f"means.{_id('options')}"
SHOWN = f"shown.{_id('options')}"


def with_settings(*inside):
    """A banner with Accept and Options; Options replaces it by another screen."""
    second = f"<template id=s>{WORDS}{''.join(inside)}</template>"
    return box(button("Accept"), button("Options", "this.parentNode.innerHTML = document.getElementById('s').innerHTML")) + second


@pytest.fixture
def day(monkeypatch):
    """day[0] is today."""
    today = ["2027-01-04"]
    monkeypatch.setattr(capture_module, "_today", lambda: today[0])
    monkeypatch.setattr(sheets, "_today", lambda: today[0])
    return today


def good(web):  # noqa: F811
    return {"banner": "b0", "reject": "b0:1", "accept": "b0:0", "notice": "yes", role(web.url(path="/privacy")): "1"}


def looked_twice(web, folder, banner, day):
    """First look, the wish to see the settings, the next day's look. Returns it and the page's fields."""
    build_town(web, banner)
    address(web, folder)
    assert look(folder)["opened"] == []  # a first look presses nothing
    fields = {"banner": "b0", "accept": "b0:0", "notice": "yes", role(web.url(path="/privacy")): "1", OPTIONS: "opens settings"}
    # "No way to reject" is refused as long as nobody has seen what Options opens.
    saved, page = answer(folder, **fields, reject="none")
    assert not saved and "nobody has seen what “Options” opens. Please ask below" in page
    saved, message = answer(folder, **fields, follow="yes")
    assert saved and "not confirmed yet; next: a look on another day" in message
    day[0] = "2027-01-05"
    return look(folder), fields


def test_reject_on_a_second_screen_needs_another_look(web, tmp_path, day):  # noqa: F811
    found, fields = looked_twice(web, tmp_path, with_settings(button("Reject all"), button("Save")), day)
    assert [[c["label"] for c in s["controls"]] for s in found["screens"]] == [["Reject all", "Save"]]
    assert (tmp_path / "look-settings-0.png").read_bytes().startswith(b"\x89PNG")
    with pytest.raises(NotReady, match="confirm the sheet|not confirmed"):
        run(tmp_path)
    form = earlier_answers(json.loads((tmp_path / "sheet.json").read_text(encoding="utf-8")), found)
    assert form["banner"] == ["b0"] and "follow" not in form  # the wish was met, the rest is kept
    saved, page = answer(tmp_path, **fields, reject="s0:0")
    assert not saved and "does the picture show what “Options” opens?" in page
    fields |= {"reject": "s0:0", SHOWN: "yes"}
    saved, message = answer(tmp_path, **fields)
    assert saved and message == "confirmed; next: capture", message
    record = run(tmp_path)
    assert record["verdict"]["whole"]["complete"], record["verdict"]
    assert record["visits"]["after_reject"]["record"]["choice"]["clicks"] == ["Options", "Reject all"]
    assert [c["label"] for c in record["banner"]["controls"]] == ["Accept", "Options"]  # the first screen only
    # Both looks are in the capture file; the day before counted as an attempt.
    assert [(x["day"], x["reached_sheet"], x["settings_opened"]) for x in record["looks"]] == [("2027-01-04", True, []), ("2027-01-05", True, ["Options"])]
    assert stand_of("practice-01", tmp_path)["needed"] == 2
    # A later attempt opens the same settings again, without being asked.
    day[0] = "2027-01-06"
    assert look(tmp_path)["opened"][0]["label"] == "Options"


def test_no_way_to_reject_anywhere_is_not_made(web, tmp_path, day):  # noqa: F811
    found, fields = looked_twice(web, tmp_path, with_settings("<label><input type=checkbox checked disabled>Necessary</label>", button("Back")), day)
    assert [c["label"] for c in found["screens"][0]["controls"]] == ["Necessary", "Back"]
    inside = {f"means.{_id('necessary')}": "neither", f"means.{_id('back')}": "neither"}
    for changes, why in [
        ({SHOWN: "no", **inside}, "nobody has seen what “Options” opens"),
        ({SHOWN: "yes"}, "what does “Necessary” do?"),
        ({SHOWN: "yes", **inside, f"means.{_id('back')}": "saves switches"}, "but “Back” is marked as one"),
        ({SHOWN: "yes", **inside, f"means.{_id('back')}": "reject"}, "but “Back” is marked as one"),
    ]:
        saved, page = answer(tmp_path, **fields, reject="none", **changes)
        assert not saved and why in page, why
    assert answer(tmp_path, **fields, reject="none", **{SHOWN: "yes"}, **inside)[0]
    record = run(tmp_path)
    assert record["verdict"]["whole"]["complete"], record["verdict"]
    assert record["visits"]["after_reject"] == {"not_made": "no way to reject was offered"}


def test_a_changed_banner_is_one_failed_attempt(web, tmp_path, day, monkeypatch):  # noqa: F811
    """A website that alternates between two banners: three attempts, then missing."""
    address(web, tmp_path)
    one, other = BANNER, box(button("Reject"), button("Accept"))
    for number, day[0] in enumerate(("2027-01-04", "2027-01-05", "2027-01-06"), 1):
        assert not (tmp_path / "missing.json").exists()
        first, then = (one, other) if number % 2 else (other, one)
        build_town(web, first)
        look(tmp_path)
        with pytest.raises(NotReady, match="one look per attempt day"):
            look(tmp_path)
        clicks = {"reject": "b0:1", "accept": "b0:0"} if first is one else {"reject": "b0:0", "accept": "b0:1"}
        assert answer(tmp_path, **{**good(web), **clicks})[0]
        build_town(web, then)
        assert not run(tmp_path)["verdict"]["whole"]["complete"]
        assert stand_of("practice-01", tmp_path)["failed"] == number
        if number < 3:
            for step in (run, look):
                with pytest.raises(NotReady, match="on another day"):
                    step(tmp_path)
    missing = json.loads((tmp_path / "missing.json").read_text(encoding="utf-8"))
    assert missing["reason"] == "banner-alternates" and missing["by"] == "the program"
    monkeypatch.setattr(capture_module, "Visit", lambda *a, **k: pytest.fail("a missing site was visited"))
    day[0] = "2027-01-07"
    for step in (run, look):
        with pytest.raises(NotReady, match="recorded as missing"):
            step(tmp_path)


def test_everything_open_is_asked_and_the_answers_count(web, tmp_path):  # noqa: F811
    build_town(web)
    for breach in (script_missing, text_left_over, similar_domain):
        breach(web, tmp_path)
    address(web, tmp_path)
    found = look(tmp_path)
    assert [f["address"] for f in found["failures"]] == [f"http://{TOWN}/gone.js"]
    assert found["undecided"] == ["town-pools.localhost"]
    fields = {"banner": "b0", "reject": "b0:1", "accept": "b0:0", "notice": "yes", role(web.url(path="/privacy")): "1"}
    saved, page = answer(tmp_path, **fields)
    assert not saved and "is this text a part of the notice? “We sell data.”" in page and "does this domain belong" in page
    asked, _ = asked_of(tmp_path)
    fields |= {f"text.{next(iter(asked['texts']))}": "belongs", "domain.town-pools.localhost": "outside"}
    saved, page = answer(tmp_path, **fields)
    assert not saved and "fail in your ordinary browser, too?" in page  # an open question is never a "no"
    gone = f"failure.{_id(asked['failures'].popitem()[0])}"
    with pytest.raises(NotReady, match="not confirmed"):
        run(tmp_path)  # no capture before every question is answered
    assert answer(tmp_path, **fields, **{gone: "yes"})[0]
    record = run(tmp_path)
    assert record["verdict"]["whole"]["complete"], record["verdict"]
    assert record["visits"]["before_choice"]["record"]["notice"]["blocks"][-1]["text"] == "We sell data."
    # Answers given before are asked again, and not lost when the sheet is saved once more.
    asked, _ = asked_of(tmp_path)
    assert [t["text"] for t in asked["texts"].values()] == ["We sell data."] and asked["domains"] == ["town-pools.localhost"]
    assert list(asked["failures"]) == [f"http://{TOWN}/gone.js"]
    # "It loads in my browser" makes the same capture incomplete, and nothing waits any more.
    saved, message = answer(tmp_path, **fields, **{gone: "no"})
    assert saved and "is now INCOMPLETE" in message
    with pytest.raises(NotReady, match="today's attempt has failed"):
        run(tmp_path)


def test_what_only_the_capture_saw_is_settled_on_that_capture(web, tmp_path, day, monkeypatch):  # noqa: F811
    build_town(web, box(button("Accept", "document.getElementById('b').remove(); document.cookie = 'choice=1; path=/'; "
                                         "document.body.append(Object.assign(document.createElement('script'), {src: '/late.js'}))"),
                        button("Reject")))
    address(web, tmp_path)
    look(tmp_path)
    assert answer(tmp_path, **good(web))[0]
    # Only after the look: a script that fails, hidden text, a domain with a similar name.
    for breach in (text_left_over, similar_domain):
        breach(web, tmp_path)
    record = run(tmp_path)
    assert {o["condition"] for o in record["verdict"]["whole"]["open"]} == {9, 10, 11}
    for step in (run, look):  # answers first, not another visit
        with pytest.raises(NotReady, match="waits for your answers"):
            step(tmp_path)
    monkeypatch.setattr(capture_module, "Visit", lambda *a, **k: pytest.fail("an answer needed a visit"))
    asked, _ = asked_of(tmp_path)
    assert list(asked["failures"]) == [f"http://{TOWN}/late.js"] and asked["domains"] == ["town-pools.localhost"]
    fields = {**good(web), f"failure.{_id(f'http://{TOWN}/late.js')}": "yes", "domain.town-pools.localhost": "own", "reason.town-pools.localhost": "its pools"}
    fields |= {f"text.{next(iter(asked['texts']))}": "belongs"}
    day[0] = "2027-01-09"  # also days later
    saved, page = answer(tmp_path, **{**fields, "reject": "b0:0", "accept": "b0:1"})
    assert not saved and "the answers about the banner can no longer be changed" in page
    saved, message = answer(tmp_path, **fields)
    assert saved and "is now COMPLETE" in message, message
    path, after = capture_module.last_capture(tmp_path)
    assert after["verdict"]["whole"]["complete"] and len(list(path.parent.glob("*.json"))) == 1
    seen = after["visits"]["before_choice"]["record"]
    assert seen["notice"]["blocks"][-1]["text"] == "We sell data." and seen["notice"]["result"] == "read"
    assert {r["domain"] for r in seen["requests"] if r["host"] == "town-pools.localhost"} == {"confirmed"}
    # What was there before the answers is kept.
    kept = after["later_answers"][0]
    assert kept["notice_before"] == record["visits"]["before_choice"]["record"]["notice"] and kept["verdict_before"] == record["verdict"]
    assert stand_of("practice-01", tmp_path)["needed"] == 1


def test_a_look_that_fails_is_a_failed_attempt(web, tmp_path, day):  # noqa: F811
    build_town(web)
    address(web, tmp_path)
    look(tmp_path)
    before = {f.name: f.read_bytes() for f in tmp_path.glob("look*") if f.name != "looks.json"}
    web.add(TOWN, "/", "Sorry.", status=403)
    for day[0] in ("2027-01-05", "2027-01-06"):
        assert "blocked" in look(tmp_path)["problem"]
        with pytest.raises(NotReady, match="on another day|recorded as missing"):
            look(tmp_path)
    # The look that got through stays as it was, and its day counts although no capture followed.
    assert [x["reached_sheet"] for x in capture_module.read_looks(tmp_path)] == [True, False, False]
    assert before == {f.name: f.read_bytes() for f in tmp_path.glob("look*") if f.name != "looks.json"}
    assert json.loads((tmp_path / "missing.json").read_text(encoding="utf-8"))["reason"] == "attempts-used-up"


@pytest.mark.parametrize("change, why", [
    (lambda web: web.add(TOWN, "/robots.txt", "User-agent: *\nDisallow: /", type="text/plain"), "does not allow"),
    (lambda web: web.add(TOWN, "/robots.txt", status=500), "not readable"),
    (lambda web: web.add(TOWN, "/", "Access denied", status=403), "blocked"),
    (lambda web: web.add(TOWN, "/", "gone", status=404), "did not load"),
], ids=["forbidden", "robots.txt broken", "blocked", "no home page"])
def test_a_look_that_does_not_get_through(web, tmp_path, change, why):  # noqa: F811
    build_town(web)
    change(web)
    address(web, tmp_path)
    found = look(tmp_path)
    assert why in found["problem"] and found["banners"] == []
    with pytest.raises(NotReady, match="did not get through"):
        what_to_answer(tmp_path)


def test_robots_of_another_domain_is_asked_before_its_page_is_opened(web, tmp_path):  # noqa: F811
    build_town(web)
    web.add(TOWN, "/", CHARSET + f"<a href='http://{WIDGET}:PORT/policy'>Privacy</a>")
    web.add(WIDGET, "/policy", "<main><p>Policy</p></main>")
    web.add(WIDGET, "/robots.txt", "User-agent: *\nDisallow: /policy", type="text/plain")
    address(web, tmp_path)
    found = look(tmp_path)
    assert found["problem"] is None and any("the notice was not read" in n for n in found["notes"])
    assert found["notice"]["parts"] == [] and [r["origin"] for r in found["robots"]] == [web.url(path=""), web.url(WIDGET, "")]
    assert found["notice"]["proposed"][0]["label"] == "Privacy"


# --- the sheet without a browser ---

def points(**more):
    """A look written by hand: one banner and one proposed link."""
    def control(label, type="button", **aria):
        return {"type": type, "label": label, "means": "", **aria}
    link = {"address": "https://x.ca/privacy", "label": "Privacy", "about": "privacy"}
    further = {"address": "https://x.ca/privacy/b", "label": "More"}
    return {"look": {"stamp": "L1", "home": "https://x.ca/", "notes": [], "screens": [], "opened": [], "banners": [
                {"controls": [control("Accept"), control("Reject non-essential"), control("Ads", "checkbox"), control("Save")],
                 "text": "We use cookies <script>alert(1)</script>", "sure": True, "picture": None}]},
            "notices": [{"result": "incomplete", "reasons": ["left over"], "blocks": [], "proposed": [link], "parts": [
                {"address": "https://x.ca/privacy", "undecided": [further],
                 "left_over": [{"place": "hidden", "text": "<b>We sell</b>"}, {"place": "frame", "text": "A frame"}]}]}],
            "failures": [{"address": "https://y.ca/a.js", "resource_type": "script", "why": "HTTP 404"}],
            "undecided": ["x-pools.ca"], "captures": [], **more}


TEXT = [f"text.{_id(_key('https://x.ca/privacy'), t)}" for t in ("<b>We sell</b>", "A frame")]
FAILED = f"failure.{_id('https://y.ca/a.js')}"
GOOD = {"banner": "b0", "accept": "b0:0", "reject": "b0:1", f"means.{_id('reject non-essential')}": "reject",
        f"means.{_id('ads')}": "neither", f"means.{_id('save')}": "saves switches", "notice": "yes",
        role("https://x.ca/privacy"): "1", role("https://x.ca/privacy/b"): "2", TEXT[0]: "belongs", TEXT[1]: "ignore",
        "domain.x-pools.ca": "own", "reason.x-pools.ca": "the town's pools", FAILED: "no"}


def built(tmp_path, changes=None, drop=()):
    p = points()
    fields = {k: [v] for k, v in {**GOOD, **(changes or {})}.items() if k not in drop}
    return build_sheet("practice-01", tmp_path, p, questions(p, {}), fields)


def test_answers_become_the_sheet(tmp_path):
    sheet, problems = built(tmp_path)
    assert problems == [] and sheet["confirmed_at"] is None  # confirmed only when it is saved
    assert sheet["banner"]["answers"] == {"Reject non-essential": "reject", "Ads": "neither", "Save": "saves switches"}
    assert sheet["banner"]["reject"] == [{"type": "button", "label": "Reject non-essential"}]
    assert sheet["notice"]["parts"] == [
        {"address": "https://x.ca/privacy", "ignore": ["A frame"], "belongs": ["<b>We sell</b>"]},
        {"address": "https://x.ca/privacy/b", "ignore": [], "belongs": []}]
    assert sheet["domains"] == {"own": {"x-pools.ca": "the town's pools"}, "outside": []} and sheet["known_failures"] == []
    assert sheet["other_failures"] == ["https://y.ca/a.js"]
    # Switches off first, then "Save"
    sheet, problems = built(tmp_path, {"reject": "b0:3", "reject_first": "b0:2"})
    assert problems == [] and [s["label"] for s in sheet["banner"]["reject"]] == ["Ads", "Save"]


@pytest.mark.parametrize("changes, drop, why", [
    ({}, ["banner"], "is there a cookie banner"),
    ({"banner": "unseen"}, [], "tell the engineer"),
    ({}, ["reject"], "which click rejects"),
    ({}, ["accept"], "which click accepts"),
    ({"accept": "none"}, [], "first screen has a way to accept"),
    ({"reject": "b0:0"}, [], "does not reject"),
    ({}, [f"means.{_id('save')}"], "not answered yet: 'Save'"),
    ({}, ["notice"], "is there a privacy page"),
    ({"notice": "none"}, [], "marked as a part"),
    ({"notice": "none", role("https://x.ca/privacy/b"): "no"}, [role("https://x.ca/privacy")], "mark this link as “no part”"),
    ({}, [role("https://x.ca/privacy")], "main privacy page"),
    ({}, [role("https://x.ca/privacy/b")], "is this page a part"),
    ({role("https://x.ca/privacy/b"): "1"}, [], "two pages"),
    ({}, [TEXT[0]], "is this text a part"),
    ({"pdf.2": "yes"}, [], "part-2.txt"),
    ({"other.0": "https://x.ca/c"}, [], "both its address"),
    ({}, ["domain.x-pools.ca"], "belong to the municipality"),
    ({}, [FAILED], "fail in your ordinary browser"),
    ({"reason.x-pools.ca": " "}, [], "short reason"),
    ({"follow": "yes"}, [], "mark the control that opens"),
    ({f"means.{_id('ads')}": "opens settings", "follow": "yes"}, [], "mark the control that opens"),  # a switch opens nothing
    ({"reject": "none"}, [], "but “Save” is marked as one"),
    ({f"means.{_id('save')}": "opens settings", "reject": "none"}, [], "nobody has seen what “Save” opens"),
    ({f"means.{_id('save')}": "opens settings", "accept": "none"}, [], "nobody has seen what “Save” opens"),
])
def test_an_open_question_is_never_a_no(tmp_path, changes, drop, why):
    problems = built(tmp_path, changes, drop)[1]
    assert any(why in p for p in problems), problems


def test_answers_given_earlier_are_asked_again(tmp_path):
    """After a further look they are no longer open, and must not get lost."""
    sheet, _ = built(tmp_path, {role("https://x.ca/privacy/b"): "no", f"failure.{_id('https://y.ca/a.js')}": "yes"})
    settled = points(failures=[], undecided=[], notices=[{"result": "read", "reasons": [], "blocks": [], "proposed": [], "parts": []}])
    asked = questions(settled, sheet)
    assert {t["text"] for t in asked["texts"].values()} == {"<b>We sell</b>", "A frame"}
    assert {link["address"] for link in asked["links"].values()} == {"https://x.ca/privacy", "https://x.ca/privacy/b"}
    assert asked["domains"] == ["x-pools.ca"] and list(asked["failures"]) == ["https://y.ca/a.js"]
    again, problems = build_sheet("practice-01", tmp_path, settled, asked, earlier_answers(sheet, settled["look"]))
    assert problems == [] and again == sheet


def test_pdf_text_is_taken_from_the_folder(tmp_path):
    (tmp_path / "part-2.txt").write_text("Copied", encoding="utf-8")
    sheet, problems = built(tmp_path, {"pdf.2": "yes"})
    assert problems == [] and sheet["notice"]["parts"][1]["pdf_text_file"] == "part-2.txt"
    assert capture_module.with_pdf_texts(sheet["notice"], tmp_path)["parts"][1]["pdf_text_file"] == str(tmp_path / "part-2.txt")


def test_the_page_shows_text_from_the_website_as_text(tmp_path):
    p = points()
    page = render("practice-01", tmp_path, p, questions(p, {}), {}, [])
    assert "<script" not in page and "&lt;script&gt;alert(1)" in page and "&lt;b&gt;We sell" in page
    assert " checked" not in page and " selected" not in page
    row = re.search(r"A frame<div.*?</tr>", page, re.S).group()
    assert "not a part" in row and "belongs to" not in row  # what cannot be read cannot be notice


def test_an_answer_to_an_older_page_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(sheets, "what_to_answer", lambda folder: points())
    asked = questions(points(), {})
    form = {k: [v] for k, v in GOOD.items()}
    assert save("practice-01", tmp_path, {**form, "version": ["old"]})[0] is False
    assert save("practice-01", tmp_path, dict(form))[0] is False and not (tmp_path / "sheet.json").exists()
    saved, message = save("practice-01", tmp_path, {**form, "version": [version_of(asked)]})
    assert saved and "1 page(s) of the notice have not been read" in message
    assert json.loads((tmp_path / "sheet.json").read_text(encoding="utf-8"))["confirmed_at"]


def test_the_server_answers_only_its_own_address(tmp_path, monkeypatch):
    monkeypatch.setattr(sheets, "what_to_answer", lambda folder: points())
    form = {k: [v] for k, v in GOOD.items()} | {"version": [version_of(questions(points(), {}))]}
    seen = []

    def open_page(url):
        assert url.startswith("http://127.0.0.1:")
        root = url.rsplit("/", 1)[0]
        for wrong in (root + "/", root + "/x"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(wrong)
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(wrong, data=b"banner=none")
        with urllib.request.urlopen(url) as page:
            seen.append(page.headers["Content-Security-Policy"])
        urllib.request.urlopen(url, data=urllib.parse.urlencode(form, doseq=True).encode()).read()
    assert serve("practice-01", tmp_path, open_page).startswith("confirmed")
    assert seen[0].startswith("default-src 'none'")


# --- the commands ---

def test_folders_and_names():
    assert folder_of("practice-01").parts[-3:] == ("runs", "practice", "practice-01")
    assert folder_of("gate-02").parts[-3:] == folder_of("sample-02").parts[-3:-1] + ("gate-02",) == ("runs", "municipal", "gate-02")
    assert folder_of("gate-11").name == "gate-11"  # a second round continues the numbers
    for wrong in ("dev-01", "test-01", "https://x.ca", "practice-1/..", "../practice-01", ""):
        with pytest.raises(NotReady):
            folder_of(wrong)


@pytest.mark.parametrize("text", [None, "", "x.ca", "https://x.ca\nhttps://y.ca", "file:///etc"])
def test_address_file_must_hold_one_address(tmp_path, text):
    if text is not None:
        (tmp_path / "address.txt").write_text(text, encoding="utf-8")
    with pytest.raises(NotReady, match="address.txt"):
        look_site("practice-01", tmp_path)


def test_commands_use_the_approved_settings_and_print_no_address(tmp_path, monkeypatch, capsys):
    """Without options every visit has a window, the approved times and no test addresses."""
    started = []

    class Stop(Exception):
        pass

    def visit(*args, **more):
        started.append(more)
        raise Stop
    monkeypatch.setattr(capture_module, "folder_of", lambda site: tmp_path)
    monkeypatch.setattr(capture_module, "Visit", visit)
    monkeypatch.delenv("ICEBERG_ENV_FILE", raising=False)
    (tmp_path / "address.txt").write_text("https://secret-town.ca", encoding="utf-8")
    with pytest.raises(Stop):
        main(["look", "practice-01"])
    assert stand_of("practice-01", tmp_path)["contact_days"] == 0  # the website was not contacted
    write_json(tmp_path / "looks.json", {"looks": [look_entry(reached_sheet=False)]})
    assert started == [{}] and PAUSE_SECONDS == 30 and Limits() == Limits(5, 10, 45)
    assert main(["look", "practice-01"]) == 1 and main(["sheet", "practice-01"]) == 1 and main(["capture", "practice-01"]) == 1
    printed = capsys.readouterr().out
    assert printed.count("NOT STARTED") == 3 and "secret-town" not in printed
