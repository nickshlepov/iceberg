"""The consent banner of a real website (src/real/banner.py), on local pages only.

Uses the local web of test_real_visit.py: made-up names lead to this computer
and every other name to nowhere. A Chrome window opens briefly for each visit.
"""
import copy

import pytest

from src.capture.capture import BANNER_CONTROLS_JS
from src.real import banner as banner_module
from src.real.banner import SheetError, check_sheet, choose, find, follow, meaning, observe
from src.real.visit import Limits
from tests.test_real_visit import LATE, TOWN, TRACKER, WIDGET, LocalWeb

CHARSET = '<meta charset="utf-8">'
# The maximum is generous: on a busy computer even a small page can need seconds to arrive.
QUICK = Limits(quiet=0.5, minimum=0.5, maximum=20)
WORDS = "<p>We use cookies to measure how this website is used.</p>"
FIXED = 'style="position:fixed;bottom:0;left:0;right:0;background:#eee"'
CLOSE = "document.getElementById('b').remove(); document.cookie = 'choice=1; path=/'"
# Shows its content only until a choice is stored, as real banners do.
ONCE = "<script>if (document.cookie.includes('choice=')) document.getElementById('b').remove()</script>"


@pytest.fixture
def web():
    local = LocalWeb()
    yield local
    local.server.shutdown()
    local.server.server_close()


def button(label, action=CLOSE, extra=""):
    return f'<button onclick="{action}" {extra}>{label}</button>'


def box(*controls, words=WORDS):
    return f'<div id=b {FIXED}>{words}{"".join(controls)}</div>{ONCE}'


def control(label, type="button"):
    return {"type": type, "label": label}


def sheet(*labels, reject=None, accept=None, **answers):
    """A confirmed sheet for a banner whose controls are all buttons."""
    return {"present": True, "controls": [control(n) for n in labels],
            "reject": reject and [control(n) for n in reject],
            "accept": accept and [control(n) for n in accept],
            "answers": {k.replace("_", " "): v for k, v in answers.items()}}


NO_BANNER = {"present": False, "controls": [], "reject": None, "accept": None}
SIMPLE = sheet("Accept", "Reject", reject=["Reject"], accept=["Accept"])


def run(web, page, confirmed, action="reject", second="<p>Privacy page</p>", limits=QUICK):
    """One whole visit: home page, choice, second page. Returns outcome and record."""
    web.add(TOWN, "/", CHARSET + page)
    web.add(TOWN, "/privacy", CHARSET + second)
    with web.visit(limits) as visit:
        visit.open(web.url())
        outcome = choose(visit, confirmed, action, web.url(path="/privacy"))
    assert visit.record["choice"] is outcome
    # The one thing that must never happen: the name of a choice without the choice.
    assert (outcome["state"] is not None) == (outcome["result"] == "made")
    return outcome, visit.record


# --- finding ---

FRAME = '<iframe src="http://{}:PORT/{}" style="position:fixed;bottom:0;width:600px;height:200px"></iframe>'
SHADOW = """<div id=host></div><script>
    const root = document.getElementById('host').attachShadow({{mode: '{}'}});
    root.innerHTML = `<style>p {{color: black}}</style><section style="position:fixed;bottom:0">%s
        <my-buttons></my-buttons><button>Reject</button></section>`;
    root.querySelector('my-buttons').attachShadow({{mode: 'open'}}).innerHTML = '<button>Accept</button>';
    </script>""" % WORDS
LONG_TEXT = "<p>" + "Our privacy notice explains cookies and consent. " * 150 + "</p>"

FOUND = {  # page -> labels of the one likely banner
    "fixed": (box(button("Accept"), button("Reject")), ["Accept", "Reject"]),
    "normal flow": (f"<div>{WORDS}<div>{button('Accept')}<a href=/c>Cookie settings</a></div></div><main>Text</main>",
                    ["Accept", "Cookie settings"]),
    "dialog": (f"<dialog open>{WORDS}<button>Agree</button></dialog>", ["Agree"]),
    "French": (box("<button>Tout accepter</button>", "<button>Tout refuser</button>",
                   words="<p>Nous utilisons des témoins pour mesurer la fréquentation.</p>"), ["Tout accepter", "Tout refuser"]),
    "in a frame": (FRAME.format(WIDGET, "banner"), ["Accept", "Reject"]),
    "in open shadow DOM": (SHADOW.format("open"), ["Accept", "Reject"]),
    "known tool, no word about cookies": (
        "<div id=onetrust-banner-sdk>Your choice matters to us<button>Continue</button></div>", ["Continue"]),
    "box in a box": (f'<div {FIXED}><div role=dialog>{WORDS}<button>Accept</button></div><button>More</button></div>',
                     ["Accept", "More"]),
    "page inside a fixed frame of its own": (
        f'<div style="position:fixed;inset:0;overflow:auto"><button>Menu</button><div>{WORDS}<button>OK</button></div>{LONG_TEXT}</div>', ["OK"]),
}
NOT_FOUND = {
    "no banner": "<p>Welcome to our town</p>",
    "hidden": f'<div style="display:none">{WORDS}<button>Accept</button></div>',
    "transparent": f'<div style="position:fixed;opacity:0">{WORDS}<button>Accept</button></div>',
    "slid out of the window": f'<div style="position:fixed;top:-900px">{WORDS}<button>Accept</button></div>',
    "small button to reopen the settings": f"<button {FIXED}>Cookie settings</button>",
    "the same in a box": f"<div {FIXED}><button>Cookie settings</button></div>",
    "privacy page with a search button": f"<main>{LONG_TEXT}</main><form>Search<button>OK</button></form>",
    "fixed menu": f"<nav {FIXED}><a href=/a>Town council</a><a href=/b>Roads and parking</a></nav>",
}


def test_finds_banners_and_nothing_else(web):
    web.add(WIDGET, "/banner", f"{WORDS}<button>Accept</button><button>Reject</button>")
    pages = {**{k: v[0] for k, v in FOUND.items()}, **NOT_FOUND}
    for i, page in enumerate(pages.values()):
        web.add(TOWN, f"/{i}", CHARSET + page)
    seen = {}
    with web.visit(QUICK) as visit:
        for i, name in enumerate(pages):
            visit.open(web.url(path=f"/{i}"))
            seen[name] = [[c["label"] for c in b.controls] for b in find(visit) if b.sure]
    assert seen == {**{k: [v[1]] for k, v in FOUND.items()}, **{k: [] for k in NOT_FOUND}}


def test_uncertain_boxes_are_proposed_as_perhaps(web):
    # Without a listed label, a box in the text or a foreign frame may be anything.
    web.add(TOWN, "/", f"<div>{WORDS}<button>Continue</button></div>" + FRAME.format(WIDGET, "video"))
    web.add(WIDGET, "/video", "This video player sets cookies when you press play. <button>Play</button>")
    with web.visit(QUICK) as visit:
        visit.open(web.url())
        found = [([c["label"] for c in b.controls], b.sure, b.in_frame) for b in find(visit)]
    assert sorted(found) == [(["Continue"], False, False), (["Play"], False, True)]


def test_closed_shadow_dom_cannot_be_searched(web):
    """A known limit, so nobody relies on it: Nick sees such a banner on the
    picture; the program does not. If he confirms it, the visit fails."""
    outcome, _ = run(web, SHADOW.format("closed"), SIMPLE)
    assert outcome["result"] == "failed" and "was not there" in outcome["reason"]


def test_banner_that_appears_late_is_seen(web, monkeypatch):
    # Put in by the test after the scroll, so that nothing depends on a clock.
    web.add(TOWN, "/", "<p>Welcome</p>")
    with web.visit(QUICK) as visit:
        visit.open(web.url())
        scroll = visit.scroll

        def scroll_then_banner():
            result = scroll()
            visit.page.evaluate("html => document.body.insertAdjacentHTML('beforeend', html)",
                                f"<div {FIXED}>{WORDS}<button>Accept</button></div>")
            return result
        monkeypatch.setattr(visit, "scroll", scroll_then_banner)
        seen = observe(visit)
    assert seen["banners"] == [] and len(seen["after_scroll"]) == 1
    assert not seen["stable"]  # noticed, not silently one or the other


def test_controls_follow_the_same_rules_as_for_synthetic_sites(web):
    web.add(TOWN, "/", f"""{CHARSET}<div id=b {FIXED}>{WORDS}<button>Accept</button><a href=/x>Reject</a>
        <span onclick="1">Decline</span><div role=button aria-label=Close>×</div><input type=submit value=OK>
        <label><input type=checkbox checked>Statistics</label><button style="display:none">Secret</button>
        <button><b>Allow</b> <i>all</i></button><span style="cursor:pointer">More</span><a>no link</a>
        <button aria-label="Close banner"><svg width=9 height=9></svg></button></div>""")
    with web.visit(QUICK) as visit:
        visit.open(web.url())
        ours = [{"type": c["type"], "label": c["label"]} for c in find(visit)[0].controls]
        theirs = visit.page.locator("#b").evaluate(BANNER_CONTROLS_JS)
        picture = find(visit)[0].picture()
    assert ours == theirs and len(ours) == 10  # "no link" too: the shared rule counts it as text
    assert picture.startswith(b"\x89PNG")


# --- what a label means ---

@pytest.mark.parametrize("label, aria, expected", [
    ("Accept all", "", "accept"), ("J’accepte", "", "accept"), (" TOUT  refuser", "", "reject"),
    ("Continue without accepting", "", "reject"),
    # Close to a listed label, but not on the list: a question
    ("Reject non-essential", "", "question"), ("Accept all cookies", "", "question"),
    ("I do not accept", "", "question"), ("Settings", "", "question"), ("", "", "question"),
    ("×", "", "close"), ("Close", "", "close"),
    ("×", "Reject all", "question"),  # the rubric's exception: labelled as a reject option
])
def test_meaning(label, aria, expected):
    assert meaning(label, aria) == expected


# --- the confirmed sheet ---

@pytest.mark.parametrize("change, why", [
    ({"present": None}, "not confirmed whether"),
    ({"controls": []}, "missing"),
    ({"present": False}, "clicks are given"),
    ({"controls": [control("Accept"), control("Reject"), control("Reject non-essential")]}, "not answered yet"),
    ({"answers": {"Accept": "reject"}}, "rubric's list"),
    ({"answers": {"×": "reject"}}, "close button"),
    ({"answers": {"Settings": "maybe"}}, "must be one of"),
    ({"reject": None}, "first screen has a way to reject"),
    ({"accept": None}, "first screen has a way to accept"),
    ({"reject": []}, "empty"),
    ({"reject": [control("Accept")]}, "does not reject"),
    ({"reject": [control("Reject non-essential")]}, "does not reject"),
    ({"reject": [control("×")]}, "does not reject"),
    ({"accept": [control("Save")], "answers": {"Save": "saves switches"}}, "does not accept"),
    ({"reject": [control("Accept"), control("Reject")]}, "itself a choice"),
    ({"reject": [control("Settings"), control("Reject")]}, "not answered"),
    # "No way to reject" means nowhere: first somebody must have seen the settings.
    ({"controls": [control("Accept"), control("Manage")], "answers": {"Manage": "opens settings"}, "reject": None}, "nobody has seen what 'Manage' opens"),
    ({"controls": [control("Reject"), control("Manage")], "answers": {"Manage": "opens settings"}, "accept": None}, "nobody has seen what 'Manage' opens"),
])
def test_incomplete_or_contradictory_sheets_are_refused(change, why):
    check_sheet(SIMPLE)
    with pytest.raises(SheetError, match=why):
        check_sheet({**copy.deepcopy(SIMPLE), **change})


def test_no_way_to_reject_after_the_settings_were_seen():
    check_sheet({"present": True, "controls": [control("Accept"), control("Manage")], "answers": {"Manage": "opens settings"},
                 "accept": [control("Accept")], "reject": None, "opened": ["Manage"]})


def test_close_button_labelled_as_reject_can_be_confirmed():
    cross = {"type": "button", "label": "×", "aria": "Reject all"}
    check_sheet({"present": True, "controls": [control("Accept"), cross], "answers": {"×": "reject"},
                 "accept": [control("Accept")], "reject": [cross]})


# --- choices that work ---

def test_reject_and_accept(web):
    load = "fetch('http://{}:PORT/x', {{mode: 'no-cors'}});"
    page = box(button("Accept", load.format(LATE) + CLOSE), button("Reject", load.format(WIDGET) + CLOSE)) \
        + f"<script>{load.format(TRACKER)}</script>"
    for host in (LATE, WIDGET, TRACKER):
        web.add(host, "/x")
    for action, called in (("reject", WIDGET), ("accept", LATE)):
        outcome, record = run(web, page, SIMPLE, action)
        assert outcome == {"asked": action, "result": "made", "state": f"after_{action}", "reason": None,
                           "clicks": [action.capitalize()]}
        phases = {r["host"]: r["phase"] for r in record["requests"] if r["domain"] == "outside"}
        assert phases == {TRACKER: "before_click", called: "after_click"}
        assert [p["arrived"] for p in record["pages"]] == [f"http://{TOWN}/", f"http://{TOWN}/privacy"]


SECOND_SCREEN = box(
    button("Accept"),
    button("Settings", f"fetch('http://{TRACKER}:PORT/x', {{mode: 'no-cors'}}); this.parentNode.innerHTML = document.getElementById('s').innerHTML"),
) + f"<template id=s>{WORDS}{button('Reject all')}{button('Save')}</template>"
SECOND_SHEET = sheet("Accept", "Settings", accept=["Accept"], reject=["Settings", "Reject all"],
                     Settings="opens settings", Save="saves switches")


def test_reject_on_a_second_screen(web):
    web.add(TRACKER, "/x")
    outcome, record = run(web, SECOND_SCREEN, SECOND_SHEET)
    assert outcome["state"] == "after_reject" and outcome["clicks"] == ["Settings", "Reject all"]
    # Opening the settings is not a choice yet, so what it loads is not "after Reject".
    assert [r["phase"] for r in record["requests"] if r["host"] == TRACKER] == ["before_click"]


def test_the_second_look_opens_settings_and_nothing_else(web):
    web.add(TOWN, "/", SECOND_SCREEN)
    other = {**SECOND_SHEET, "controls": [control(n) for n in ("Accept", "Settings", "Help", "Save", "Reject all")],
             "answers": {**SECOND_SHEET["answers"], "Help": "neither"}}
    with web.visit(QUICK) as visit:
        visit.open(web.url())
        for label in ("Accept", "Reject all", "Save", "Help", "Never asked"):  # refused before anything is pressed
            with pytest.raises(SheetError, match="opens the settings"):
                follow(visit, other, control(label))
        with pytest.raises(SheetError):  # marked, but not a control of the first screen
            follow(visit, {**SECOND_SHEET, "controls": [control("Accept")]}, control("Settings"))
        with pytest.raises(SheetError):  # a switch never opens settings
            follow(visit, {**other, "controls": [control("Settings", "checkbox")]}, control("Settings", "checkbox"))
        screen = follow(visit, SECOND_SHEET, control("Settings"))
        assert [c["label"] for c in screen[0].controls] == ["Reject all", "Save"]
    assert "choice" not in {c["name"] for c in visit.record["cookies"]}


def test_banner_in_a_frame_can_be_pressed(web):
    web.add(WIDGET, "/banner", WORDS + button("Accept", "parent.postMessage('a', '*')") + button("Reject", "parent.postMessage('r', '*')"))
    page = f"<div id=b>{FRAME.format(WIDGET, 'banner')}</div><script>onmessage = (m) => {{ if (m.data === 'r') {{ {CLOSE} }} }}</script>"
    outcome, _ = run(web, page, SIMPLE)
    assert outcome["state"] == "after_reject"


def test_banner_in_shadow_dom_can_be_pressed(web):
    page = SHADOW.format("open").replace("<button>Reject</button>",
                                         "<button onclick=\"document.getElementById('host').remove()\">Reject</button>")
    outcome, _ = run(web, page, SIMPLE)
    assert outcome["state"] == "after_reject"


def test_label_answered_by_nick_is_pressed(web):
    page = box(button("Accept"), button("Reject non-essential"))
    confirmed = sheet("Accept", "Reject non-essential", accept=["Accept"], reject=["Reject non-essential"])
    with pytest.raises(SheetError, match="not answered yet"):
        run(web, page, confirmed)
    confirmed["answers"] = {"Reject non-essential": "reject"}
    outcome, _ = run(web, page, confirmed)
    assert outcome["state"] == "after_reject"


# --- facts about the site: "not made", never "after reject" ---

@pytest.mark.parametrize("page, confirmed, reason", [
    ("<p>Welcome</p>", NO_BANNER, "no banner"),
    (box(button("Accept")), sheet("Accept", accept=["Accept"]), "no way to reject was offered"),
    (box(button("×")), sheet("×"), "no way to reject was offered"),
], ids=["no banner", "no reject", "only a close button"])
def test_nothing_to_reject(web, page, confirmed, reason):
    outcome, record = run(web, page, confirmed)
    assert (outcome["result"], outcome["state"], outcome["reason"]) == ("not made", None, reason)
    assert outcome["clicks"] == [] and "choice" not in {c["name"] for c in record["cookies"]}
    assert {r["phase"] for r in record["requests"]} == {"before_click"}


# --- failures: never "after reject" ---

SWITCHES = "<label><input type=checkbox checked disabled>Necessary</label><label><input type=checkbox {}>Statistics</label>"
SAVE = sheet(accept=None, reject=["Save"], Save="saves switches")


def save_sheet(statistics_first=False):
    controls = [control("Necessary", "checkbox"), control("Statistics", "checkbox"), control("Save")]
    steps = [control("Statistics", "checkbox")] if statistics_first else []
    return {"present": True, "controls": controls, "accept": None, "reject": steps + [control("Save")],
            "answers": {"Necessary": "neither", "Statistics": "neither", "Save": "saves switches"}}


def test_saving_switches_rejects_only_if_all_are_off(web):
    on, off = (box(SWITCHES.format(state), button("Save")) for state in ("checked", ""))
    outcome, record = run(web, on, save_sheet())
    assert outcome["result"] == "failed" and "switches still on: 'Statistics'" in outcome["reason"]
    assert "choice" not in {c["name"] for c in record["cookies"]}  # nothing was pressed
    assert run(web, off, save_sheet())[0]["state"] == "after_reject"
    # Turned off first, as a confirmed click of its own
    assert run(web, on, save_sheet(statistics_first=True))[0]["clicks"] == ["Statistics", "Save"]
    # A switch that is on in a part of the banner nobody sees also counts.
    hidden = box(SWITCHES.format(""), "<div style='display:none'><input type=checkbox checked aria-label=Hidden></div>", button("Save"))
    assert "'Hidden'" in run(web, hidden, save_sheet())[0]["reason"]


def test_saving_without_any_switch_proves_nothing(web):
    confirmed = sheet("Save", reject=["Save"], Save="saves switches")
    outcome, _ = run(web, box(button("Save")), confirmed)
    assert outcome["result"] == "failed" and "no switches" in outcome["reason"]


RETURNS = box(button("Accept", "document.getElementById('b').remove()"), button("Reject", "document.getElementById('b').remove()"))
FAILURES = {
    "click does nothing": (box(button("Accept"), button("Reject", "")), SIMPLE, "<p>x</p>", "did not close"),
    "another box takes its place": (
        box(button("Accept"), button("Reject", f"this.parentNode.innerHTML = `{WORDS}<button>Yes, continue</button>`")),
        SIMPLE, "<p>x</p>", "did not close"),
    "banner returns": (RETURNS, SIMPLE, RETURNS, "returned on the second page"),
    "control is covered": (
        box(button("Accept"), button("Reject")) + '<div style="position:fixed;inset:0;z-index:9"></div>',
        SIMPLE, "<p>x</p>", "could not be clicked"),
    "scrolling closes it": (
        box(button("Accept"), button("Reject")) + "<div style='height:4000px'></div><script>onscroll = () => document.getElementById('b')?.remove()</script>",
        SIMPLE, "<p>x</p>", "not there after the scroll"),
    "banner missing in this visit": ("<p>Welcome</p>", SIMPLE, "<p>x</p>", "not there before the scroll"),
    "banner has changed": (box(button("Accept"), button("Decline")), SIMPLE, "<p>x</p>", "not there before the scroll"),
    "banner although none confirmed": (box(button("Accept")), NO_BANNER, "<p>x</p>", "although 'no banner'"),
    "two controls with the same label": (
        box(button("Accept"), button("Reject"), button("Reject")),
        sheet("Accept", "Reject", "Reject", reject=["Reject"], accept=["Accept"]), "<p>x</p>", "found 2 times"),
}


@pytest.mark.parametrize("name", FAILURES)
def test_failures_are_never_after_reject(web, name, monkeypatch):
    monkeypatch.setattr(banner_module, "CLICK_SECONDS", 1)
    page, confirmed, second, reason = FAILURES[name]
    outcome, _ = run(web, page, confirmed, second=second)
    assert outcome["result"] == "failed" and outcome["state"] is None
    assert reason in outcome["reason"]


@pytest.mark.parametrize("path", ["/blocked", "/no-such-page"], ids=["error page with text", "empty error"])
def test_second_page_that_does_not_load(web, path):
    web.add(TOWN, "/", box(button("Accept"), button("Reject")))
    web.add(TOWN, "/blocked", "Access denied", status=403)
    with web.visit(QUICK) as visit:
        visit.open(web.url())
        outcome = choose(visit, SIMPLE, "reject", web.url(path=path))
    assert outcome["result"] == "failed" and "second page" in outcome["reason"]


@pytest.mark.parametrize("path", ["/blocked", "/no-such-page"], ids=["error page with text", "empty error"])
def test_home_page_that_does_not_load_is_not_a_page_without_banner(web, path):
    web.add(TOWN, "/blocked", "Access denied", status=403)
    with web.visit(QUICK) as visit:
        visit.open(web.url(path=path))
        outcome = choose(visit, NO_BANNER, "reject", web.url())
    assert outcome["result"] == "failed" and "home page did not load" in outcome["reason"]


def test_an_error_in_the_middle_leaves_the_visit_failed(web, monkeypatch):
    def broken(*args):
        raise RuntimeError("made up")
    web.add(TOWN, "/", box(button("Accept"), button("Reject")))
    with pytest.raises(RuntimeError), web.visit(QUICK) as visit:
        visit.open(web.url())
        monkeypatch.setattr(banner_module, "_expect_none", broken)  # after the click
        choose(visit, SIMPLE, "reject", web.url())
    assert visit.record["choice"]["result"] == "failed" and visit.record["choice"]["state"] is None


def test_unreadable_frame_is_not_taken_for_no_banner(web, monkeypatch):
    monkeypatch.setattr(banner_module, "PAGE_SCRIPT", "() => { throw new Error('made up') }")
    outcome, _ = run(web, "<p>Welcome</p>", NO_BANNER)
    assert outcome["result"] == "failed" and "could not be searched" in outcome["reason"]
