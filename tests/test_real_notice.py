"""The privacy notice of a real website (src/real/notice.py), on local pages only.

Uses the local web of test_real_visit.py: made-up names lead to this computer
and every other name to nowhere. A Chrome window opens briefly for each visit;
many small pages are read in one visit to keep the number of windows low.
"""
import copy
import json
from pathlib import Path

import pytest

from src.bundle.notice import number_notice
from src.capture.capture import NOTICE_BLOCKS_JS
from src.real import notice as notice_module
from src.real.banner import SheetError
from src.real.domains import SiteDomains
from src.real.notice import _key, check_notice_sheet, propose, read_notice, read_page, second_page
from src.real.visit import Limits
from tests.test_real_visit import LATE, TOWN, TRACKER, WIDGET, LocalWeb

REPO = Path(__file__).resolve().parents[1]
CHARSET = '<meta charset="utf-8">'
# The maximum is generous: on a busy computer even a small page can need seconds to arrive.
QUICK = Limits(quiet=0.5, minimum=0.5, maximum=20)
FILLER = ("The town collects your name and address to answer your request and keeps them for two years. "
          "You can ask the clerk to see or correct your information. We share nothing with other organisations. ")
MAIN = "<main><h1>Privacy</h1><p>" + FILLER * 2 + "</p>{}</main>"


@pytest.fixture
def web():
    local = LocalWeb()
    yield local
    local.server.shutdown()
    local.server.server_close()


def texts(blocks):
    return [b["text"] for b in blocks]


def read_all(web, pages):
    """Read many small pages in one visit. pages: {name: html}."""
    found = {}
    for i, html in enumerate(pages.values()):
        web.add(TOWN, f"/p{i}", CHARSET + html)
    with web.visit(QUICK) as visit:
        for i, name in enumerate(pages):
            visit.open(web.url(path=f"/p{i}"))
            found[name] = read_page(visit, [], {})
    return found


def run(web, sheet, home='<footer><a href="/privacy">Privacy</a></footer>', limits=QUICK):
    """One whole visit before a choice. Returns the notice and the record."""
    web.add(TOWN, "/", CHARSET + home)
    with web.visit(limits) as visit:
        visit.open(web.url())
        outcome = read_notice(visit, sheet)
    assert visit.record["notice"] is outcome
    # The one thing that must never happen: incomplete without a reason, or the reverse.
    assert (outcome["result"] == "incomplete") == bool(outcome["reasons"])
    return outcome, visit.record


def sheet_for(web, *paths, **more):
    return {"present": True, "parts": [{"address": web.url(path=p)} for p in paths], "declined": [], **more}


# --- reading: page -> the texts captured and the places left over ---

READS = {"nothing left over": {
    "ordinary page": ("<header>Town</header><nav><a href=/>Home</a></nav><main><h1>Privacy</h1><p>One.</p><ul><li>Two</li></ul></main><footer>Town hall, Main St</footer>",
                      ["Privacy", "One.", "Two"], []),
    "plain boxes": ("<main><h2>Use</h2><div>We use your name.</div><div><span>We keep </span><b>nothing</b>.</div></main>",
                    ["Use", "We use your name.", "We keep nothing."], []),
    "list in a list": ("<main><ul><li>We collect:<ul><li>names</li><li>addresses</li></ul>and no more</li></ul></main>",
                       ["We collect:", "names", "addresses", "and no more"], []),
    "line breaks": ("<main><div>First line<br>goes on.<br><br>Second.</div></main>", ["First line goes on.", "Second."], []),
    "table": ("<main><table><tr><th>What<th>Why<tr><td>Name<td>Reply</table></main>", ["What", "Why", "Name", "Reply"], []),
    "note for screen readers inside a sentence": (
        '<main><p>We use <a href=/x>Analytics<span style="position:absolute;left:-9999px">(opens in a new window)</span></a> to count visits.</p></main>',
        ["We use Analytics (opens in a new window) to count visits."], []),
    "closed accordions": (
        """<main><details><summary>Retention</summary><p>Two years.</p>loose text</details>
        <h3><button aria-expanded=false aria-controls=a>Sharing</button></h3><div id=a hidden>With nobody.</div>
        <h3><button aria-expanded=false>Contact</button></h3><div style="display:none"><p>The clerk.</p></div></main>""",
        ["Retention", "Two years.", "loose text", "Sharing", "With nobody.", "Contact", "The clerk."], []),
    "open shadow DOM": (
        """<main><my-text></my-text></main><script>document.querySelector('my-text').attachShadow({mode: 'open'})
        .innerHTML = '<style>p{}</style><p>Inside the shadow.</p>'</script>""", ["Inside the shadow."], []),
    "picture, comment and script are no text": ("<main><p>Text.</p><!-- note --><script>var a = 'hidden'</script><noscript>No script</noscript></main>",
                                                ["Text."], []),
    "form field": ("<main><p>Text.</p><select><option>French</select></main>", ["Text."], []),
    "no main element": ("<header>Town</header><div><h1>Privacy</h1><p>" + FILLER + "</p></div><footer>Main St</footer>",
                        ["Privacy", FILLER.strip()], []),
}, "controls and hidden text": {
    "accordion that loads on a click": ("<main><button aria-expanded=false aria-controls=a>Sharing</button><div id=a></div></main>",
                                        ["Sharing"], [("opens on a click", "Sharing")]),
    "accordion whose panel does not exist": ("<main><button aria-expanded=false aria-controls=a>Sharing</button><p>Other.</p></main>",
                                             ["Sharing", "Other."], [("opens on a click", "Sharing")]),
    "details without content": ("<main><details><summary>Sharing</summary></details></main>",
                                ["Sharing"], [("opens on a click", "Sharing")]),
    "read more": ("<main><p>Text.</p><button>Read more</button></main>", ["Text.", "Read more"], [("opens on a click", "Read more")]),
    "hidden text without a control": ('<main><p>Text.</p><div style="display:none">We sell data.</div></main>',
                                      ["Text."], [("hidden", "We sell data.")]),
    "hidden word inside a sentence": ('<main><p>We keep <span style="display:none">never</span>data.</p></main>',
                                      ["We keep data."], [("hidden", "never")]),
}, "other boxes": {
    "text beside the content area": ("<div>We also sell data.</div><div><a href=/a>Roads</a></div><main><p>Text.</p></main>",
                                     ["Text."], [("outside", "We also sell data.")]),
    "second content area": ("<main><p>A longer first text.</p></main><div role=main><p>Second.</p></div>",
                            ["A longer first text."], [("outside", "Second.")]),
    "box over the text": (f'<main><p>{FILLER}</p><div style="position:fixed;bottom:0">Sign up for news</div></main>',
                          [FILLER.strip()], [("overlay", "Sign up for news")]),
    "footer without the right element": (f'<div>{FILLER}</div><div class="site-footer">Town hall<a href=/a>Roads</a></div>',
                                         [FILLER.strip()], [("looks like a menu or footer", "Town hallRoads")]),
    "text that is in the page but not shown": (
        """<main><p>Text.</p><div id=h>We sell data.</div></main><script>
        document.getElementById('h').attachShadow({mode: 'open'}).innerHTML = '<p>Shown.</p>'</script>""",
        ["Text.", "Shown."], [("not shown", "We sell data.")]),
    "sealed box": ("""<main><p>Text.</p><my-box style="display:block"></my-box></main><script>
        document.querySelector('my-box').attachShadow({mode: 'closed'}).innerHTML = '<p>Nobody can read this.</p>'</script>""",
                   ["Text."], [("unreadable box", "<my-box>")]),
    "embedded document": ("<main><p>Text.</p><embed type='application/pdf' src='/x.pdf' width=300 height=300></main>",
                          ["Text."], [("embedded document", "embedded document application/pdf")]),
    "frame": (f"<main><p>Text.</p></main><iframe src='http://{WIDGET}:PORT/policy'></iframe>", ["Text."], [("frame", "Policy text in a frame")]),
}}


@pytest.mark.parametrize("group", READS)
def test_every_passage_is_captured_or_left_over(web, group):
    web.add(WIDGET, "/policy", "<h2>Policy</h2>text in a frame")
    found = read_all(web, {k: v[0] for k, v in READS[group].items()})
    seen = {k: (texts(f["blocks"]), [(p["place"], p["text"]) for p in f["left_over"]]) for k, f in found.items()}
    assert seen == {k: (v[1], v[2]) for k, v in READS[group].items()}


def test_kinds_and_levels(web):
    page = read_all(web, {"x": """<main><h1>A</h1><div role=heading aria-level=3>B</div><p>C</p><ul><li>D</li></ul>
        <details><summary><h4>E</h4></summary>F</details><div>G</div></main>"""})["x"]
    assert [(b["kind"], b["level"], b["text"]) for b in page["blocks"]] == [
        ("heading", 1, "A"), ("heading", 3, "B"), ("paragraph", None, "C"), ("list_item", None, "D"),
        ("heading", 4, "E"), ("paragraph", None, "F"), ("paragraph", None, "G")]


def test_what_is_skipped_is_listed(web):
    page = read_all(web, {"x": f"""<header>Town of X</header><div style="display:none">Closed menu</div>
        <main><nav><a href=#a>Use</a></nav><p>{FILLER}</p><img alt="A scan" width=400 height=300></main>"""})["x"]
    assert {(s["place"], s["text"]) for s in page["skipped"]} == {
        ("site frame", "Town of X"), ("hidden outside", "Closed menu"), ("menu", "Use")}
    assert page["pictures"] == ["A scan"] and page["left_over"] == []


def test_second_check_notices_what_the_reader_missed(web, monkeypatch):
    # A reader that loses list items, as a fault in it might.
    broken = notice_module.PAGE_SCRIPT.replace("return {root:", "passages.splice(0, passages.length, ...passages.filter((p) => p.kind !== 'list_item')); return {root:")
    assert broken != notice_module.PAGE_SCRIPT
    monkeypatch.setattr(notice_module, "PAGE_SCRIPT", broken)
    page = read_all(web, {"x": "<main><p>Text.</p><ul><li>We sell data.</li></ul></main>"})["x"]
    assert page["left_over"] == [{"place": "missed by the reader", "text": "We sell data."}]


def test_same_blocks_as_for_synthetic_sites(web):
    """On the development sites the new reader and the old one must agree."""
    synthetic = REPO / "data" / "synthetic"
    with web.visit(QUICK) as visit:
        for site in ("dev-01", "dev-02"):
            file = json.loads((synthetic / "clickpaths" / f"{site}.json").read_text(encoding="utf-8"))["notice"]
            html = (synthetic / "sites" / site / file.lstrip("/")).read_text(encoding="utf-8")
            # Scripts are left out: only the text is compared.
            web.add(TOWN, f"/{site}", html.replace("<script", "<template").replace("</script", "</template"))
            visit.open(web.url(path=f"/{site}"))
            page, old = read_page(visit, [], {}), visit.page.evaluate(NOTICE_BLOCKS_JS)
            assert page["blocks"] == old["blocks"] and len(old["blocks"]) > 5, site


# --- what Nick marks on the sheet ---

def test_marked_text_is_ignored_or_taken_in_its_place(web):
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(
        '<div style="display:none">We sell data.</div><p>Last.</p><div style="display:none">Was this helpful?</div>'))
    sheet = sheet_for(web, "/privacy")
    outcome, _ = run(web, sheet)
    assert outcome["result"] == "incomplete" and "2 passage(s) of text left over" in outcome["reasons"][0]
    sheet["parts"][0].update(belongs=["We sell  data."], ignore=["Was this helpful?"])
    outcome, _ = run(web, sheet)
    assert outcome["result"] == "read" and texts(outcome["blocks"])[-2:] == ["We sell data.", "Last."]
    assert texts(outcome["parts"][0]["ignored"]) == ["Was this helpful?"]
    sheet["parts"][0]["belongs"].append("A text that has gone")
    outcome, _ = run(web, sheet)
    assert outcome["result"] == "incomplete" and "not on the page" in outcome["reasons"][0]


def test_what_cannot_be_read_cannot_be_marked_as_notice(web):
    web.add(TOWN, "/privacy", CHARSET + MAIN.format("<button aria-expanded=false aria-controls=a>Sharing</button><div id=a></div>"))
    sheet = sheet_for(web, "/privacy")
    sheet["parts"][0]["belongs"] = ["Sharing"]
    outcome, _ = run(web, sheet)
    assert outcome["result"] == "incomplete" and "left over" in outcome["reasons"][0]


# --- a notice in several parts ---

def test_five_parts_are_one_notice_in_the_confirmed_order(web):
    paths = ["/privacy", "/privacy/b", "/privacy/a", "/privacy/d", "/privacy/c"]
    links = "".join(f"<a href={p}>{p}</a> " for p in paths)
    for p in paths:
        web.add(TOWN, p, CHARSET + MAIN.format(f"<p>This is {p}.</p>" + links))
    outcome, record = run(web, sheet_for(web, *paths))
    assert (outcome["result"], outcome["reasons"]) == ("read", [])
    assert [(b["part"], b["text"]) for b in outcome["blocks"] if b["text"].startswith("This is")] == [
        (n, f"This is {p}.") for n, p in enumerate(paths, 1)]
    # Each part says which page it came from, and each was opened once.
    assert [(p["number"], p["address"]) for p in outcome["parts"]] == [(n, web.url(path=p)) for n, p in enumerate(paths, 1)]
    assert [p["asked"] for p in record["reading"]["pages"]] == [f"http://{TOWN}{p}" for p in paths]
    # The present bundle format takes it as it is: one notice, numbered throughout.
    numbered = number_notice(outcome["blocks"])
    ids = [s["id"] for b in numbered if b["type"] != "heading" for s in b["sentences"]]
    assert ids == [f"S{i}" for i in range(1, len(ids) + 1)] and not any("part" in b for b in numbered)


def test_more_than_five_parts_are_incomplete(web):
    outcome, record = run(web, sheet_for(web, "/1", "/2", "/3", "/4", "/5", "/6"))
    assert outcome["result"] == "incomplete" and "6 parts" in outcome["reasons"][0]
    assert record["reading"]["pages"] == [] and outcome["blocks"] == []


def test_a_further_part_nobody_decided_on(web):
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(
        f"""<a href=/privacy/retention>Retention</a><a href=/protection-of-personal-information>More</a><a href=/roads>Roads</a>
        <a href=/privacy#top>Top</a><a href="http://{TRACKER}:PORT/privacy">Privacy of our supplier</a><a href="mailto:a@b.c">Privacy officer</a>"""))
    sheet = sheet_for(web, "/privacy")
    outcome, _ = run(web, sheet)
    part = outcome["parts"][0]
    assert [x["label"] for x in part["undecided"]] == ["Retention", "More"]
    assert [x["label"] for x in part["other_links"]] == ["Privacy of our supplier"]
    assert outcome["result"] == "incomplete" and "undecided" in outcome["reasons"][0]
    sheet["declined"] = [web.url(path=p) for p in ("/privacy/retention", "/protection-of-personal-information")]
    assert run(web, sheet)[0]["result"] == "read"


def test_a_part_that_cannot_be_read_makes_the_notice_incomplete(web):
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(""))
    web.add(TOWN, "/blocked", MAIN.format(""), status=403)
    web.add(TOWN, "/moved", status=302, headers=[("Location", "/privacy")])
    web.add(TOWN, "/never", MAIN.format("<script>let n = 0; setInterval(() => document.cookie = 'c' + n++ + '=1', 200)</script>"))
    web.add(TOWN, "/empty", "<main></main>")
    web.add(TRACKER, "/policy", MAIN.format(""))
    cases = {"/blocked": "did not load", "/missing": "did not load", "/moved": "the website sent the visit to another address",
             "/never": "did not settle", "/empty": "has no text"}
    # Each case is the second of two parts; the first one is fine.
    for path, why in cases.items():
        outcome, _ = run(web, sheet_for(web, "/privacy", path), limits=Limits(0.5, 0.5, 8) if path == "/never" else QUICK)
        assert outcome["result"] == "incomplete" and outcome["reasons"] == [f"part 2: {why}"], path
    sheet = sheet_for(web, "/privacy")
    sheet["parts"].append({"address": web.url(TRACKER, "/policy")})
    assert "the site does not link to it" in run(web, sheet)[0]["reasons"][0]


def test_another_domain_counts_if_the_site_links_to_it(web):
    web.add(TRACKER, "/policy", CHARSET + MAIN.format(""))
    sheet = {"present": True, "parts": [{"address": web.url(TRACKER, "/policy")}]}
    outcome, record = run(web, sheet, home=f'<footer><a href="http://{TRACKER}:PORT/policy">Privacy</a></footer>')
    assert outcome["result"] == "read"
    assert record["requests"] and {r["host"] for r in record["requests"]} == {TOWN}  # reading it is no evidence


def test_notice_in_a_frame_can_be_confirmed_as_a_part(web):
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(f'<iframe src="http://{WIDGET}:PORT/policy"></iframe>'))
    web.add(WIDGET, "/policy", CHARSET + "<h2>Cookies</h2><p>We use none.</p>")
    assert "left over" in run(web, sheet_for(web, "/privacy"))[0]["reasons"][0]
    sheet = sheet_for(web, "/privacy")
    sheet["parts"].append({"address": web.url(WIDGET, "/policy")})
    outcome, _ = run(web, sheet)
    assert outcome["result"] == "read" and texts(outcome["blocks"])[-2:] == ["Cookies", "We use none."]


def test_pdf(web, tmp_path):
    for path, type in (("/privacy.pdf", "application/pdf"), ("/document/12", "application/pdf")):
        web.add(TOWN, path, "%PDF-1.4 made up", type=type)
        outcome, _ = run(web, sheet_for(web, path))
        assert outcome["reasons"] == ["part 1: is a PDF; its text has to be copied into a file"], path
    copied = tmp_path / "text.txt"
    sheet = {"present": True, "parts": [{"address": web.url(path="/privacy.pdf"), "pdf_text_file": str(copied)}]}
    home = '<a href="/privacy.pdf">Privacy</a>'
    assert "could not be read" in run(web, sheet, home)[0]["reasons"][0]
    copied.write_text("\n\n", encoding="utf-8")
    assert "is empty" in run(web, sheet, home)[0]["reasons"][0]
    copied.write_text("Privacy\n\n" + FILLER * 2 + "\nsame paragraph\n \nLast.", encoding="utf-8")
    outcome, _ = run(web, sheet, home)
    assert outcome["result"] == "read" and outcome["parts"][0]["source"] == "copied by hand from a PDF"
    assert texts(outcome["blocks"])[0] == "Privacy" and texts(outcome["blocks"])[1].endswith("same paragraph")
    assert len(outcome["blocks"]) == 3


def test_very_short_notice_has_to_be_confirmed(web):
    web.add(TOWN, "/privacy", "<main><p>We collect nothing.</p></main>")
    assert "very little text" in run(web, sheet_for(web, "/privacy"))[0]["reasons"][0]
    assert run(web, sheet_for(web, "/privacy", short=True))[0]["result"] == "read"


# --- no privacy page ---

NONE = {"present": False, "parts": [], "declined": []}


def test_no_privacy_page_is_a_result_of_its_own(web):
    outcome, _ = run(web, NONE, home="<p>Welcome</p><a href=/cookies>Cookies</a><a href=/terms-of-use>Terms</a>")
    assert outcome["result"] == "no privacy page" and outcome["blocks"] == []
    assert number_notice(outcome["blocks"]) == []


@pytest.mark.parametrize("home", [
    "<a href=/privacy>Our policy</a>",
    "<a href=/mfippa>Freedom of Information</a>",  # Q7: a general page counts if it is the only one
    '<nav style="display:none"><a href=/p>Protection de la vie privée</a></nav>',
    f'<iframe src="http://{WIDGET}:PORT/links"></iframe>',
], ids=["address", "general page", "closed menu, French", "in a frame"])
def test_no_privacy_page_although_there_is_a_link(web, home):
    web.add(WIDGET, "/links", "<a href=/x>Privacy</a>")
    outcome, _ = run(web, NONE, home=home)
    assert outcome["result"] == "incomplete" and "there is a link" in outcome["reasons"][0]


def test_declined_link_does_not_speak_against_no_page(web):
    sheet = {**NONE, "declined": [web.url(path="/privacy")]}
    assert run(web, sheet)[0]["result"] == "no privacy page"


@pytest.mark.parametrize("sheet", [NONE, None], ids=["none confirmed", "page confirmed"])
def test_home_page_that_does_not_load_is_not_a_site_without_notice(web, sheet):
    with web.visit(QUICK) as visit:
        visit.open(web.url(path="/no-such-page"))
        outcome = read_notice(visit, sheet or sheet_for(web, "/privacy"))
    assert outcome["result"] == "incomplete" and outcome["reasons"] == ["the home page did not load"]


def test_unreadable_page_is_not_a_site_without_notice(web, monkeypatch):
    monkeypatch.setattr(notice_module, "PAGE_SCRIPT", "() => { throw new Error('made up') }")
    outcome, _ = run(web, NONE, home="<p>Welcome</p>")
    assert outcome["result"] == "incomplete" and "could not be searched" in outcome["reasons"][0]


def test_an_error_in_the_middle_leaves_the_notice_incomplete(web, monkeypatch):
    def broken(*args):
        raise RuntimeError("made up")
    monkeypatch.setattr(notice_module, "_read_part", broken)
    web.add(TOWN, "/", "<p>Welcome</p>")
    with pytest.raises(RuntimeError), web.visit(QUICK) as visit:
        visit.open(web.url())
        read_notice(visit, sheet_for(web, "/privacy"))
    assert visit.record["notice"]["result"] == "incomplete" and visit.record["notice"]["reasons"]


# --- proposals ---

def test_proposals_the_likeliest_first(web):
    web.add(TOWN, "/", f"""{CHARSET}<nav><a href=/roads>Roads</a><a href=/foi>Access to Information</a></nav>
        <main><a href=/privacy-statement>Privacy statement</a></main>
        <div style="position:fixed;bottom:0"><p>We use cookies to count visits.</p><button>Accept</button><a href=/cookie-policy>Cookie policy</a></div>
        <footer><a href="/legal">Terms of use</a><a href="/doc.pdf">Politique de confidentialité</a>
        <a href="http://{TRACKER}:PORT/p">Privacy of the supplier</a></footer>""")
    with web.visit(QUICK) as visit:
        visit.open(web.url())
        found = propose(visit)
    assert [(c["about"], c["label"], c["where"], c["domain"], c["pdf"]) for c in found] == [
        ("privacy", "Politique de confidentialité", "footer", "own", True),
        ("privacy", "Privacy of the supplier", "footer", "outside", False),
        ("privacy", "Privacy statement", "content", "own", False),
        ("access to information", "Access to Information", "menu", "own", False),
        ("cookies", "Cookie policy", "banner", "own", False),
        ("terms", "Terms of use", "footer", "own", False)]


# --- the banner on the privacy page, and the evidence ---

def test_banner_is_left_out_but_a_section_about_cookies_is_not(web):
    banner = '<div style="position:fixed;bottom:0"><p>We use cookies to count visits.</p><button>Accept</button></div>'
    section = "<div><p>Our cookies last one day.</p><button>OK</button></div>"
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(section) + banner)
    outcome, _ = run(web, sheet_for(web, "/privacy"), home=banner + "<a href=/privacy>Privacy</a>")
    assert outcome["result"] == "read" and texts(outcome["blocks"])[-2:] == ["Our cookies last one day.", "OK"]
    assert {s["place"] for s in outcome["parts"][0]["skipped"]} == {"banner"}


def test_reading_the_notice_adds_nothing_to_the_evidence(web):
    web.add(TRACKER, "/home.js", type="text/javascript")
    web.script(LATE, "/notice.js", "document.cookie = 'outside=1'")
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(
        f'<script src="http://{LATE}:PORT/notice.js"></script><script src="/gone.js"></script>'),
        headers=[("Set-Cookie", "from_notice=1; Path=/")])
    outcome, record = run(web, sheet_for(web, "/privacy"), home=f"""<a href=/privacy>Privacy</a>
        <script src="http://{TRACKER}:PORT/home.js"></script><script>document.cookie = 'home=1; path=/'</script>""")
    assert outcome["result"] == "read" and record["evidence_closed"]
    assert {r["host"] for r in record["requests"]} == {TOWN, TRACKER}
    assert "/privacy" not in {r["path"] for r in record["requests"]}
    assert [c["name"] for c in record["cookies"]] == ["home"]
    assert {a["name"] for a in record["arrivals"]} == {TRACKER, "home"}
    assert len(record["pages"]) == 1 and len(record["settling"]) == 1 and record["not_loaded"] == []
    # What went wrong while reading is kept apart; Chrome's own list stays explained.
    assert [f["address"] for f in record["reading"]["not_loaded"]] == [f"http://{TOWN}/gone.js"]
    assert LATE not in record["not_explained"]


@pytest.mark.parametrize("state", ["clicked", "choice made"])
def test_parts_are_never_opened_after_a_choice(web, state):
    web.add(TOWN, "/", "<p>Welcome</p>")
    with pytest.raises(RuntimeError, match="before a choice"), web.visit(QUICK) as visit:
        visit.open(web.url())
        if state == "clicked":
            visit.phase = "after_click"
        else:
            visit.record["choice"] = {"result": "not made"}
        read_notice(visit, sheet_for(web, "/privacy"))
    assert visit.record["reading"]["pages"] == [] and visit.record["notice"]["result"] == "incomplete"


# --- without a browser ---

GOOD = {"present": True, "parts": [{"address": "https://x.ca/privacy"}, {"address": "https://x.ca/b"}], "declined": []}


@pytest.mark.parametrize("change, why", [
    ({"present": None}, "not confirmed whether"),
    ({"present": False}, "pages are given"),
    ({"parts": []}, "missing"),
    ({"parts": [{"address": "privacy"}]}, "no usable address"),
    ({"parts": [{"address": "https://x.ca/p"}, {"address": "http://www.x.ca/p/#top"}]}, "given twice"),
    ({"parts": [{"address": "https://x.ca/p", "ignore": ["A  b"], "belongs": ["A b"]}]}, "marked as notice and as no notice"),
    ({"declined": ["https://x.ca/b"]}, "confirmed and declined"),
])
def test_contradictory_sheets_are_refused(change, why):
    check_notice_sheet(GOOD)
    with pytest.raises(SheetError, match=why):
        check_notice_sheet({**copy.deepcopy(GOOD), **change})


def test_second_page_after_a_choice():
    home, domains = "https://x.ca/", SiteDomains("https://x.ca/", {"x-town.ca": "same town"})

    def page(address, **more):
        return second_page({"present": True, "parts": [{"address": address, **more}, {"address": "https://x.ca/b"}]}, home, domains)
    assert page("https://x.ca/privacy") == "https://x.ca/privacy"
    assert page("https://x-town.ca/privacy") == "https://x-town.ca/privacy"
    assert page("https://other.ca/privacy") == page("https://x.ca/p.pdf") == page("https://x.ca/12", pdf_text_file="x") == home
    assert second_page({"present": False, "parts": []}, home, domains) == home


def test_same_page():
    assert _key("http://www.x.ca/a/#top") == _key("https://x.ca/a")
    assert _key("https://x.ca/a?id=1") != _key("https://x.ca/a?id=2")
    assert _key("https://x.ca/#/privacy") != _key("https://x.ca/#/home")


def test_approved_number_of_parts():
    assert notice_module.MAX_PARTS == 5
