"""When is a capture of a real website complete? (src/real/complete.py, robots.py
and the capture command), on local pages only.

Uses the local web of test_real_visit.py: made-up names lead to this computer
and every other name to nowhere. First each condition alone, on a record written
by hand; then whole captures of local pages that break one condition each.
"""
import copy
import json
import types

import pytest

from src.real import capture as capture_module
from src.real import robots
from src.real.banner import meaning
from src.real.capture import NotReady, capture_site, write_json
from src.real.complete import CONDITIONS, judge
from src.real.visit import Limits, VisitRefused
from tests.test_real_banner import ONCE, WORDS, box, button, control, sheet as banner_sheet
from tests.test_real_notice import CHARSET, MAIN
from tests.test_real_visit import HOSTS, LATE, TOWN, TRACKER, WIDGET, LocalWeb, windowless

QUICK = Limits(quiet=0.5, minimum=0.5, maximum=20)
SIMILAR = "town-pools.localhost"  # a name like the town's own
NO_BANNER = {"present": False, "controls": [], "answers": {}, "reject": None, "accept": None}
SIMPLE = banner_sheet("Accept", "Reject", reject=["Reject"], accept=["Accept"])


@pytest.fixture
def web():
    local = LocalWeb()
    yield local
    local.server.shutdown()
    local.server.server_close()


# --- a record written by hand ---

def visit_record(*phases, choice=None, home="https://x.ca/", **more):
    """One visit: a tracker is called once in each of the phases."""
    record = {
        "test": True, "browser": "159", "pages": [{"asked": home, "arrived": home, "status": 200, "error": None}],
        "settling": [{"after": "open", "settled": True}], "not_loaded": [], "blocks": [], "problems": [], "profile_deleted": True,
        "requests": [{"host": "x.ca", "path": "/", "resource_type": "document", "phase": "before_click", "source": "page", "domain": "own"}]
        + [{"host": "www.google-analytics.com", "path": f"/{p}", "resource_type": "fetch", "phase": p, "source": "page",
            "domain": "outside"} for p in phases],
        "cookies": [{"name": "_ga", "domain": ".x.ca", "path": "/", "expires_in_days": 730.0, "http_only": False, "partitioned": False}],
        "banner_checks": [{"when": w, "as_confirmed": True} for w in ("before the scroll", "after the scroll")],
        "reading": {"pages": [], "settling": [], "not_loaded": []}, **more}
    if choice:
        record["choice"] = {"asked": choice, "result": "made", "state": f"after_{choice}", "reason": None, "clicks": [choice.capitalize()]}
    return record


def entry(record, minute):
    return {"started": f"2027-01-01T10:{minute}:00+00:00", "ended": f"2027-01-01T10:{minute}:30+00:00",
            "clock_gap_seconds": 0.0, "record": record}


def good_record(png_sha256="0" * 64):
    notice = {"result": "read", "reasons": [], "blocks": [
        {"kind": "heading", "level": 1, "text": "Privacy", "part": 1},
        {"kind": "paragraph", "level": None, "text": "We use your name to reply. We keep it for a year.", "part": 1}]}
    record = {
        "site": "practice-01", "captured_at": "2027-01-01T10:00:00+00:00", "harness_version": "real-0.3.0", "test": True,
        "browser": "159", "finished": True, "problems": [],
        "sheet": {"home": "https://x.ca/", "confirmed_at": "2027-01-01T09:00:00+00:00", "banner": copy.deepcopy(SIMPLE),
                  "notice": {"present": True, "parts": [{"address": "https://x.ca/privacy"}], "declined": []},
                  "domains": {"own": {}, "outside": []}, "known_failures": []},
        "robots": [{"origin": "https://x.ca", "result": "rules", "status": 200, "text": "", "allows": {"https://x.ca/": True, "https://x.ca/privacy": True}}],
        "banner": {"present": True, "text": "We use cookies.", "screenshot_sha256": png_sha256,
                   "controls": [{**control(n), "means": meaning(n)} for n in ("Accept", "Reject")]},
        "visits": {"before_choice": entry(visit_record("before_click", notice=notice), "01"),
                   "after_reject": entry(visit_record("before_click", choice="reject"), "02"),
                   "after_accept": entry(visit_record("before_click", "after_click", choice="accept"), "03")}}
    record["verdict"] = judge(record)
    return record


def not_made(record, visit, reason):
    record["visits"][visit] = {"not_made": reason}
    record["sheet"]["banner"][visit.removeprefix("after_")] = None


def open_conditions(verdict):
    assert verdict["complete"] == (not verdict["open"])  # never one without the other
    return {o["condition"] for o in verdict["open"]}


def change(path, value):
    """path: "visits.after_reject.record.blocks"; deletes if value is None."""
    def apply(record):
        *way, last = path.split(".")
        for step in way:
            record = record[int(step) if step.isdecimal() else step]
        last = int(last) if last.isdecimal() else last
        if value is None:
            del record[last]
        else:
            record[last] = value
    return apply


def both(*changes):
    def apply(record):
        for c in changes:
            c(record)
    return apply


B, R, A = ("visits.before_choice.record", "visits.after_reject.record", "visits.after_accept.record")
FAILED = {"asked": "reject", "result": "failed", "state": None, "reason": "the banner did not close after the click", "clicks": ["Reject"]}
ONE_BREACH = [  # (what, change, condition, does it also count for "before a choice" alone?)
    ("robots.txt not read", change("robots", []), 1, True),
    ("robots.txt not readable", change("robots.0.result", "not readable"), 1, True),
    ("robots.txt forbids the privacy page", change("robots.0.allows", {"https://x.ca/": True, "https://x.ca/privacy": False}), 1, True),
    ("home page with an error", change(f"{B}.pages.0.status", 500), 2, True),
    ("sent elsewhere after Reject", change(f"{R}.pages.0.arrived", "https://x.ca/sorry"), 2, False),
    ("no page opened", change(f"{A}.pages", []), 2, False),
    ("blocked before a choice", change(f"{B}.blocks", [{"page": "https://x.ca/", "sign": "HTTP 403"}]), 3, True),
    ("blocked after Accept", change(f"{A}.blocks", [{"page": "https://x.ca/", "sign": "HTTP 403"}]), 3, False),
    ("sheet not confirmed", change("sheet.confirmed_at", ""), 4, True),
    ("banner gone after the scroll", change(f"{B}.banner_checks.1.as_confirmed", False), 5, True),
    ("banner never looked at", change(f"{A}.banner_checks", []), 5, False),
    ("visit after Reject missing", change("visits.after_reject", None), 6, False),
    ("not made, although Reject was offered", change("visits.after_reject", {"not_made": "no way to reject was offered"}), 6, False),
    ("made, although there was no Reject", change("sheet.banner.reject", ""), 6, False),
    ("click not verified", change(f"{R}.choice", FAILED), 7, False),
    ("no choice recorded", change(f"{A}.choice", None), 7, False),
    ("the other choice recorded", change(f"{R}.choice.state", "after_accept"), 7, False),
    ("home page did not settle", change(f"{B}.settling.0.settled", False), 8, True),
    ("privacy page did not settle", change(f"{B}.reading.settling", [{"after": "open", "settled": False}]), 8, True),
    ("nothing about settling", change(f"{R}.settling", []), 8, False),
    ("script did not load", change(f"{R}.not_loaded", [{"address": "https://y.ca/a.js"}]), 9, False),
    ("script of the privacy page did not load", change(f"{B}.reading.not_loaded", [{"address": "https://y.ca/a.js"}]), 9, True),
    ("another failure than the known one", both(change("sheet.known_failures", ["https://y.ca/b.js"]),
                                                change(f"{B}.not_loaded", [{"address": "https://y.ca/a.js"}])), 9, True),
    ("text left over", both(change(f"{B}.notice.result", "incomplete"), change(f"{B}.notice.reasons", ["part 1: left over"])), 10, True),
    ("notice not read", change(f"{B}.notice", None), 10, True),
    ("no privacy page, but the sheet has one", change(f"{B}.notice.result", "no privacy page"), 10, True),
    ("similar domain in a request", lambda r: r["visits"]["before_choice"]["record"]["requests"].append(
        {"host": "cdn.exampleville-pools.ca", "domain": "outside"}), 11, True),
    ("similar domain in a cookie only", change(f"{A}.cookies", [{"domain": ".exampleville-pools.ca"}]), 11, False),
    ("browser problem", change(f"{R}.problems", ["the page crashed"]), 12, False),
    ("profile not deleted", change(f"{B}.profile_deleted", False), 12, True),
    ("computer slept", change("visits.after_accept.clock_gap_seconds", 400.0), 12, False),
    ("stopped before the end", change("finished", False), 12, False),
    ("more than an hour", change("visits.after_accept.ended", "2027-01-01T11:01:01+00:00"), 12, False),
]


def test_a_good_record_is_complete():
    assert good_record()["verdict"] == {"whole": {"complete": True, "open": []}, "before_choice": {"complete": True, "open": []}}


@pytest.mark.parametrize("breach, number, alone", [b[1:] for b in ONE_BREACH], ids=[b[0] for b in ONE_BREACH])
def test_each_condition_alone_makes_the_capture_incomplete(breach, number, alone):
    record = good_record()
    if number == 11:  # needs a home page whose name can be resembled
        record = json.loads(json.dumps(record).replace("x.ca", "exampleville.ca"))
        assert judge(record)["whole"]["complete"]
    breach(record)
    verdict = judge(record)
    assert open_conditions(verdict["whole"]) == {number}
    assert open_conditions(verdict["before_choice"]) == ({number} if alone else set())


def test_every_condition_has_a_case():
    assert {b[2] for b in ONE_BREACH} == set(range(1, len(CONDITIONS) + 1)) and len(CONDITIONS) == 12


def test_answers_on_the_sheet_settle_failures_and_domains():
    record = json.loads(json.dumps(good_record()).replace("x.ca", "exampleville.ca"))
    seen = record["visits"]["before_choice"]["record"]
    seen["not_loaded"] = [{"address": "https://y.ca/a.js"}]
    seen["cookies"].append({"domain": "exampleville-pools.ca"})
    assert open_conditions(judge(record)["whole"]) == {9, 11}
    record["sheet"]["known_failures"] = ["https://y.ca/a.js"]
    record["sheet"]["domains"]["outside"] = ["exampleville-pools.ca"]
    assert judge(record)["whole"]["complete"]


def test_facts_about_the_site_do_not_make_it_incomplete():
    record = good_record()
    not_made(record, "after_reject", "no way to reject was offered")
    assert judge(record)["whole"]["complete"]
    record = good_record()
    record["sheet"]["banner"] = NO_BANNER
    for visit in ("after_reject", "after_accept"):
        record["visits"][visit] = {"not_made": "no banner"}
    assert judge(record)["whole"]["complete"]
    record["visits"]["after_reject"] = {"not_made": "no time"}  # not a fact about the site
    assert open_conditions(judge(record)["whole"]) == {6}


@pytest.mark.parametrize("record", [{}, {"visits": {}}, {**good_record(), "visits": {}}], ids=["empty", "no visits", "only the sheet"])
def test_what_is_missing_counts_against_the_capture(record):
    verdict = judge(record)
    assert not verdict["whole"]["complete"] and not verdict["before_choice"]["complete"]


def test_an_error_while_checking_counts_against_the_capture():
    record = good_record()
    record["visits"]["after_reject"]["record"]["settling"] = 7  # nonsense, as from a damaged file
    assert judge(record)["whole"]["open"] == [
        {"condition": 8, "name": "every page settled", "why": "could not be checked (TypeError)"}]


# --- robots.txt ---

RULES = """# made up
User-agent: OtherBot
Disallow: /
User-agent: *
User-agent: Third
Disallow: /private/   # with a note
Disallow: /*.pdf$
Disallow: /search
Allow: /search/help
Disallow: /caf%C3%A9
Disallow:
Sitemap: https://x.ca/map.xml
"""


@pytest.mark.parametrize("path, allowed", [
    ("", True), ("/", True), ("/privacy", True), ("/private/a", False), ("/private", True),
    ("/a/policy.pdf", False), ("/a/policy.pdf?x=1", True), ("/search?q=a", False), ("/search/help/me", True),
    ("/café/menu", False), ("/caf%C3%A9", False)])
def test_rules_of_robots(path, allowed):
    found = {"result": "rules", "text": RULES}
    assert robots.allows(found, "https://x.ca" + path) is allowed


def test_robots_that_forbids_everything_or_nothing():
    page = "https://x.ca/privacy"
    assert not robots.allows({"result": "rules", "text": "User-agent: *\r\nDisallow: /"}, page)
    assert robots.allows({"result": "rules", "text": "User-agent: *\nDisallow: /\nAllow: /"}, page)  # a tie
    assert robots.allows({"result": "rules", "text": "<html>Not a robots file</html>"}, page)
    assert robots.allows({"result": "no restrictions", "text": ""}, page)
    assert not robots.allows({"result": "not readable", "text": ""}, page)


def test_reading_robots(web):
    """Nick's decision: 4xx means no restrictions; 5xx or no answer, not readable."""
    web.add(TOWN, "/robots.txt", "User-agent: *\nDisallow: /a", type="text/plain")
    web.add(TRACKER, "/robots.txt", "no", status=403)
    web.add(WIDGET, "/robots.txt", "", status=503)
    web.add("www." + TOWN, "/robots.txt", status=301, headers=[("Location", f"http://{TOWN}:PORT/robots.txt")])
    with web.visit(QUICK) as visit:
        def read(host):
            found = robots.read(visit, robots.origin(web.url(host, "/some/page")))
            return found["result"], found["status"]
        assert read(TOWN) == ("rules", 200)
        assert read(TRACKER) == ("no restrictions", 403)
        assert read(LATE) == ("no restrictions", 404)  # an empty 404
        assert read(WIDGET) == ("not readable", 503)
        assert read("www." + TOWN) == ("rules", 200)
        assert read("nowhere.example") == ("not readable", None)
        web.add(TOWN, "/robots.txt", "x", type="application/octet-stream", headers=[("Content-Disposition", "attachment")])
        assert read(TOWN)[0] == "not readable"


# --- whole captures of local pages ---

def call(host, path="/x"):
    return f"fetch('http://{host}:PORT{path}', {{mode: 'no-cors'}});"


CLOSE = "document.getElementById('b').remove(); document.cookie = 'choice=1; path=/';"
BANNER = box(button("Accept", call(LATE) + CLOSE), button("Reject", call(WIDGET) + CLOSE))
FOOTER = "<footer><a href=/privacy>Privacy</a></footer>"
TRACKS = f"<script src='http://{TRACKER}:PORT/t.js'></script>"


def build_town(web, banner=BANNER, home="", privacy=""):
    web.add(TOWN, "/robots.txt", "User-agent: *\nDisallow: /admin", type="text/plain")
    web.add(TOWN, "/", CHARSET + "<p>Welcome to our town</p><div style='height:1500px'></div>" + TRACKS + home + FOOTER + banner)
    web.add(TOWN, "/privacy", CHARSET + MAIN.format(privacy) + banner)
    web.script(TRACKER, "/t.js")
    for host in (LATE, WIDGET, TRACKER, SIMILAR):
        web.add(host, "/x")


def look_entry(day=None, **more):
    """One look in looks.json, which got through today unless told otherwise."""
    return {"stamp": "L1", "day": day or capture_module._today(), "contact": True, "reached_sheet": True, "problem": None, "own_failure": None,
            "robots_forbids": False, "settings_opened": [], **more}


def confirm(web, folder, banner=SIMPLE, **more):
    """The files a look and a confirmed sheet leave behind."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "address.txt").write_text(web.url() + "\n", encoding="utf-8")
    write_json(folder / "look.json", {"stamp": "L1", "address": web.url(), "problem": None})
    write_json(folder / "looks.json", {"looks": [look_entry()]})
    write_json(folder / "sheet.json", {
        "look": "L1", "home": web.url(), "confirmed_at": "2027-01-01T09:00:00+00:00", "banner": banner,
        "notice": {"present": True, "parts": [{"address": web.url(path="/privacy")}], "declined": []},
        "domains": {"own": {}, "outside": []}, "known_failures": [], **more})


def options(limits=QUICK):
    return {"limits": limits, "test_hosts": [*HOSTS, SIMILAR], "windowless": windowless()}


def run(folder, limits=QUICK):
    path, record = capture_site("practice-01", folder, pause=0, **options(limits))
    assert json.loads(path.read_text(encoding="utf-8")) == record  # the file says the same
    return record


def hosts(record, visit, phase="after_click"):
    return {r["host"] for r in record["visits"][visit]["record"]["requests"] if r["domain"] == "outside" and r["phase"] == phase}


def test_a_whole_capture_is_complete(web, tmp_path):
    build_town(web)
    confirm(web, tmp_path)
    record = run(tmp_path)
    assert record["verdict"]["whole"] == {"complete": True, "open": []} and record["verdict"]["before_choice"]["complete"]
    assert hosts(record, "before_choice", "before_click") == {TRACKER}
    assert hosts(record, "after_reject") == {WIDGET} and hosts(record, "after_accept") == {LATE}
    assert record["test"] is True  # a trial can never pass as a capture of a real website
    # The operating system, in the capture and in every visit
    systems = [record["system"], *(v["record"]["system"] for v in record["visits"].values())]
    assert all(s == systems[0] and s["name"] and s["version"] for s in systems)
    shot = next((tmp_path / "captures").glob("*-banner.png")).read_bytes()
    assert shot.startswith(b"\x89PNG") and [c["label"] for c in record["banner"]["controls"]] == ["Accept", "Reject"]
    assert record["visits"]["before_choice"]["record"]["notice"]["result"] == "read"


@pytest.mark.parametrize("banner, confirmed, reasons", [
    ("", NO_BANNER, ["no banner", "no banner"]),
    (box(button("Accept")), banner_sheet("Accept", accept=["Accept"]), ["no way to reject was offered", None]),
    (box(button("×")), banner_sheet("×"), ["no way to reject was offered", "no way to accept was offered"]),
], ids=["no banner", "no reject", "only a close button"])
def test_what_the_site_does_not_offer_is_not_made_and_still_complete(web, tmp_path, monkeypatch, banner, confirmed, reasons):
    started = []
    real = capture_module.Visit
    monkeypatch.setattr(capture_module, "Visit", lambda *a, **k: started.append(1) or real(*a, **k))
    build_town(web, banner)
    confirm(web, tmp_path, confirmed)
    record = run(tmp_path)
    assert record["verdict"]["whole"]["complete"], record["verdict"]
    assert [record["visits"][v].get("not_made") for v in ("after_reject", "after_accept")] == reasons
    assert len(started) == 2 + reasons.count(None)  # robots.txt, before a choice, and only what can be made
    assert record["visits"]["after_reject"] == {"not_made": reasons[0]}  # no evidence under this name


def forbid(web, folder):
    web.add(TOWN, "/robots.txt", "User-agent: *\nDisallow: /privacy", type="text/plain")


def robots_error(web, folder):
    web.add(TOWN, "/robots.txt", status=500)


def moved(web, folder):
    web.add(TOWN, "/", status=302, headers=[("Location", "/new")])
    web.add(TOWN, "/new", BANNER)


def blocked(web, folder):
    web.add(TOWN, "/", "Sorry.", status=403)  # no telling words: the status alone must do


def human_check_that_goes_away(web, folder):
    # Shown first, gone by itself after a moment; the page then looks normal.
    web.add(TOWN, "/real", web.answers[(TOWN, "/")]["body"])
    web.add(TOWN, "/", """<title>Just a moment...</title><p>Verifying you are human</p><script>
        setTimeout(() => fetch('/real').then(r => r.text()).then(t => {
            document.open(); document.write(t); document.close() }), 400)</script>""")


def other_banner(web, folder):
    web.add(TOWN, "/", CHARSET + FOOTER + box(button("Accept"), button("Decline")))


def click_does_nothing(web, folder):
    web.add(TOWN, "/", CHARSET + FOOTER + box(button("Accept"), button("Reject", "")))


def never_settles(web, folder):
    web.add(TOWN, "/", web.answers[(TOWN, "/")]["body"] + "<script>let n = 0; setInterval(() => document.cookie = 'c' + n++ + '=1', 150)</script>")


def script_missing(web, folder):
    web.add(TOWN, "/", web.answers[(TOWN, "/")]["body"] + "<script src=/gone.js></script>")


def text_left_over(web, folder):
    web.add(TOWN, "/privacy", web.answers[(TOWN, "/privacy")]["body"].replace("</main>", "<div hidden>We sell data.</div></main>"))


def similar_domain(web, folder):
    web.add(TOWN, "/", web.answers[(TOWN, "/")]["body"] + f"<script>{call(SIMILAR)}</script>")


def not_confirmed_part(web, folder):
    web.add(TOWN, "/privacy", web.answers[(TOWN, "/privacy")]["body"].replace("</main>", "<a href=/privacy/more>More</a></main>"))


# page that breaks a condition -> the open conditions, the visits that were begun
BREACHES = {
    forbid: ({1}, 0), robots_error: ({1}, 0), moved: ({2}, 1), blocked: ({2, 3}, 1), human_check_that_goes_away: ({3}, 1),
    other_banner: ({4, 5}, 1), click_does_nothing: ({7}, 3), never_settles: ({8}, 3), script_missing: ({9}, 3),
    text_left_over: ({10}, 3), similar_domain: ({11}, 3), not_confirmed_part: ({10}, 3),
}


@pytest.mark.parametrize("breach", BREACHES, ids=lambda b: b.__name__)
def test_a_page_that_breaks_a_condition(web, tmp_path, breach):
    expected, begun = BREACHES[breach]
    build_town(web)
    confirm(web, tmp_path)
    breach(web, tmp_path)
    record = run(tmp_path, Limits(0.5, 0.5, 4) if breach is never_settles else QUICK)
    found = open_conditions(record["verdict"]["whole"])
    # After an early stop later conditions are open too: nothing was recorded for them.
    assert expected <= found if begun < 3 else expected == found, record["verdict"]
    assert min(found) == min(expected) and len(record["visits"]) == begun


def test_banner_that_is_missing_in_one_visit(web, tmp_path, monkeypatch):
    build_town(web)
    confirm(web, tmp_path)
    naps = []

    def nap(seconds):  # the pause before each visit; before the third one the banner goes
        naps.append(seconds)
        if len(naps) == 3:
            web.add(TOWN, "/", "<p>Welcome</p>" + FOOTER)
    import time
    monkeypatch.setattr(capture_module, "time", types.SimpleNamespace(sleep=nap, time=time.time, monotonic=time.monotonic))
    verdict = run(tmp_path)["verdict"]
    assert open_conditions(verdict["whole"]) == {5, 7} and verdict["before_choice"]["complete"]


def test_a_stop_in_the_middle_leaves_an_incomplete_capture(web, tmp_path, monkeypatch):
    def stop(*args):
        saved = json.loads(next((tmp_path / "captures").glob("*.json")).read_text(encoding="utf-8"))
        assert not saved["verdict"]["whole"]["complete"]  # so already while it runs
        raise KeyboardInterrupt
    build_town(web)
    confirm(web, tmp_path)
    monkeypatch.setattr(capture_module, "choose", stop)
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path)
    saved = json.loads(next((tmp_path / "captures").glob("*.json")).read_text(encoding="utf-8"))
    assert {6, 7, 12} <= open_conditions(saved["verdict"]["whole"]) and saved["problems"] == ["stopped: KeyboardInterrupt"]
    assert saved["verdict"]["before_choice"]["complete"]  # the fallback's verdict is independent


# --- what must be ready before a capture ---

@pytest.mark.parametrize("file, changes, why", [
    ("sheet.json", {"confirmed_at": None}, "not confirmed"),
    ("sheet.json", {"look": "L0"}, "new look"),
    ("look.json", {"problem": "blocked"}, "new look"),
    ("look.json", {"address": "https://other.ca"}, "address has changed"),
    ("sheet.json", {"banner": {**SIMPLE, "reject": None}}, "cannot be used"),
    ("looks.json", {"looks": [look_entry("2026-12-31")]}, "starts with a fresh look"),
])
def test_no_capture_without_a_valid_sheet(tmp_path, monkeypatch, file, changes, why):
    fake = types.SimpleNamespace(url=lambda path="/": "https://x.ca" + path)
    confirm(fake, tmp_path)
    write_json(tmp_path / file, {**json.loads((tmp_path / file).read_text(encoding="utf-8")), **changes})
    monkeypatch.setattr(capture_module, "Visit", lambda *a, **k: pytest.fail("a browser was started"))
    with pytest.raises(NotReady, match=why):
        capture_site("practice-01", tmp_path)
    assert not (tmp_path / "captures").exists()


def test_refused_while_the_key_file_is_named(tmp_path, monkeypatch):
    monkeypatch.setenv("ICEBERG_ENV_FILE", "made-up value")
    with pytest.raises(VisitRefused):
        capture_site("practice-01", tmp_path)
