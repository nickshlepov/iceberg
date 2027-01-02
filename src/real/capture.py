"""Capture a real website: look, confirm the sheet, capture.

Usage, from the repository root, one site at a time:
    python -m src.real.capture look practice-01      one visit; clicks nothing
    python -m src.real.capture sheet practice-01     Nick answers the look sheet
    python -m src.real.capture capture practice-01   up to three visits, then the verdict
    python -m src.real.capture compare practice-01   the last two captures (differences.py)
    python -m src.real.capture gate practice-01      a capture and Nick's own browser (gate.py)
    python -m src.real.capture missing practice-01 --reason robots   it cannot be captured

The address of a site stands only in its private folder, in address.txt:
practice sites in runs/practice/<name>/, all others in runs/municipal/<name>/.
Neither is in Git. Commands and messages use the name, never the address.

In the folder of a site:
    address.txt      the home page, one line, written by Nick
    look.json        what the last look saw that got through; its pictures start with "look-"
    looks.json       every look, also those that did not get through
    missing.json     only if the site cannot be captured: why
    sheet.json       Nick's answers
    part-2.txt       only if part 2 of the notice is a PDF: its text, copied by Nick
    captures/        one file per capture, and the banner's picture
    bundles/         see bundle.py
    comparisons/     see differences.py
    browser/         Nick's own visits, see gate.py

Attempts (Nick's decisions; attempts.py). An attempt is a day on which the site was
contacted, by a look or a capture. Each one starts with a fresh look, one per day, and
a capture is made on the day of its look. After three failed attempts, or on five days
in all, the site is recorded as missing. A look may press the controls that open the
banner's settings, if Nick has marked them on an earlier sheet, and nothing else.

Nick's answers about failed scripts, left-over text and similar domains also settle a
capture that exists (conditions 9, 10 and 11). They never need a new visit.

The visits of a capture, each in a fresh browser:
    before a choice  home page, scroll; then the evidence is closed and the
                     privacy notice is read for its text
    after Reject     home page, scroll, Reject, second page
    after Accept     the same with Accept
A visit the site makes impossible (no banner, no way to reject) is written down
as "not made" and no browser is started for it. It is never called "after Reject".

A capture is saved as incomplete before its first visit, so a stop at any point
leaves it that way. The conditions for "complete" are in complete.py.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error

from src.capture.capture import REPO
from src.real import attempts, robots
from src.real.attempts import PROGRAM, SLEEP
from src.baseline.rules import _norm as norm
from src.real.banner import ChoiceFailed, SheetError, _loaded, _signature, check_sheet, check_without_choice, choose, find, follow, observe
from src.real.complete import ACTIONS, BEFORE, CLOCK_GAP_SECONDS, VISITS, is_complete, judge, undecided_domains, why_not_made
from src.real.domains import SiteDomains
from src.real.notice import NOTICE_LIKE, check_notice_sheet, decide, propose, read_notice, second_page
from src.real.visit import VISIT_VERSION, Visit, VisitRefused, refuse_if_key_file_named, this_system

PAUSE_SECONDS = 30  # between two visits, to be no burden for the website
NAME = re.compile(r"(practice|gate|sample)-\d{2,3}")
# After these conditions have failed in the first visit, more visits are pointless.
STOP_AT = (1, 2, 3, 4, 5)
MISSING = "missing.json"
# Why a site cannot be captured. Nick can give the first three; the program sets the rest.
BY_HAND = {"no-website": "no website of its own", "cannot-open": "my ordinary browser cannot open it", "robots": "robots.txt forbids it"}
REASONS = {**BY_HAND, "attempts-used-up": "attempts used up", "banner-alternates": "banner alternates"}


class NotReady(Exception):
    """Something has to be done first; the message says what, without an address."""


# --- files ---

def folder_of(site: str) -> Path:
    if not NAME.fullmatch(site):
        raise NotReady("the name must look like practice-01, gate-01 or sample-01")
    return REPO / "runs" / ("practice" if site.startswith("practice") else "municipal") / site


def read_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def read_address(folder: Path) -> str:
    file = folder / "address.txt"
    address = file.read_text(encoding="utf-8-sig").strip() if file.is_file() else ""
    parts = urlsplit(address)
    if parts.scheme not in ("http", "https") or not parts.hostname or len(address.split()) != 1:
        raise NotReady("address.txt in the folder of this site must hold the home page's address, "
                       "one line starting with https://")
    return address


def last_capture(folder: Path) -> tuple[Path, dict] | None:
    """Files are named by UTC time, so the last name is the newest."""
    files = sorted((folder / "captures").glob("*.json"))
    return (files[-1], read_json(files[-1])) if files else None


def with_pdf_texts(notice_sheet: dict, folder: Path) -> dict:
    """The sheet names a copied text only by its file name; here it gets its folder."""
    parts = [{**p, "pdf_text_file": str(folder / p["pdf_text_file"])} if p.get("pdf_text_file") else p
             for p in notice_sheet["parts"]]
    return {**notice_sheet, "parts": parts}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H%M%SZ")


def _today() -> str:
    return date.today().isoformat()  # the day where the computer is, not UTC


# --- attempts and missing sites ---

def read_looks(folder: Path) -> list[dict]:
    return (read_json(folder / "looks.json") or {"looks": []})["looks"]


def read_captures(folder: Path) -> list[dict]:
    return [read_json(f) for f in sorted((folder / "captures").glob("*.json"))]


def stand_of(site: str, folder: Path) -> dict:
    return attempts.stand(read_looks(folder), read_captures(folder), site.startswith("gate"), _today())


def record_missing(site: str, folder: Path, reason: str, note: str = "") -> None:
    """The site cannot be captured and is counted as missing, with its reason."""
    write_json(folder / MISSING, {"site": site, "recorded_at": _now().isoformat(timespec="seconds"), "reason": reason, "note": note,
                                  "by": "the program" if reason not in BY_HAND else "Nick"})


def missing_by_hand(site: str, folder: Path, reason: str | None, note: str) -> None:
    """Nick gives a reason from the list; the program checks what it can."""
    if reason not in BY_HAND:
        raise NotReady("please give one of these reasons: " + "; ".join(f"--reason {k} ({v})" for k, v in BY_HAND.items())
                       + '. Anything else can stand beside it as a note: --note "..."')
    if not folder.is_dir():
        raise NotReady("there is no folder for this site")  # so that a mistyped name does not become a missing site
    _refuse_if_closed(site, folder)
    looks, captures = read_looks(folder), read_captures(folder)
    seen = any(entry["reached_sheet"] for entry in looks)
    if any(is_complete(r) for r in captures):
        raise NotReady("there is a complete capture of this site")
    if reason == "robots" and not _robots_forbade(looks, captures):
        raise NotReady("robots.txt did not forbid it on the last visit. If it cannot be read, that is a failed attempt")
    if reason == "cannot-open" and (seen or not looks):
        raise NotReady("a look has got through to this website" if seen else "please make a look first, so that it is known whether the program can open it")
    if reason == "no-website" and seen and not note:
        raise NotReady('a look has got through to a website; please explain with --note "..."')
    record_missing(site, folder, reason, note)


def _robots_forbade(looks: list[dict], captures: list[dict]) -> bool:
    last = [(x["stamp"], x["robots_forbids"]) for x in looks]
    last += [(_stamp(datetime.fromisoformat(r["captured_at"])), any(f["result"] == robots.RULES and not all(f["allows"].values()) for f in r["robots"]))
             for r in captures]
    return bool(last) and max(last)[1]


def close_if_used_up(site: str, folder: Path) -> bool:
    """Records the site as missing once its attempts are used up. Never by hand."""
    now = stand_of(site, folder)
    if now["used_up"] and not (folder / MISSING).is_file():
        record_missing(site, folder, "banner-alternates" if now["alternates"] else "attempts-used-up")
    return now["used_up"]


def judged(folder: Path) -> bool:
    """Is there a finished gate sheet on two complete captures?"""
    return any(all(read_json(f)["result"]["pair"]["complete"]) for f in folder.glob("browser/*/gate.json"))


def _refuse_if_closed(site: str, folder: Path) -> None:
    if (folder / MISSING).is_file():
        raise NotReady("this site is recorded as missing; it is not visited again")
    if site.startswith("gate") and judged(folder):
        raise NotReady("the gate sheet of this site is finished; another visit could only change the result")


def check_may_contact(site: str, folder: Path, step: str) -> None:
    _refuse_if_closed(site, folder)
    if close_if_used_up(site, folder):
        raise NotReady("the attempts at this site are used up; it is now recorded as missing")
    why = attempts.why_not(stand_of(site, folder), step, _today())
    if why:
        raise NotReady(why)


class _Clock:
    """On a Mac the steady clock stands still while the computer sleeps, the
    clock on the wall does not. Waiting times would then be wrong."""

    def __init__(self):
        self.wall, self.steady = time.time(), time.monotonic()

    def gap(self) -> float:
        return round((time.time() - self.wall) - (time.monotonic() - self.steady), 1)


# --- the look ---

def look_site(site: str, folder: Path, pause: float = PAUSE_SECONDS, **options) -> dict:
    """One visit that shows Nick what there is. Presses nothing, except that it
    opens the banner's settings if an earlier sheet asks for it. options go to Visit."""
    refuse_if_key_file_named()
    address = read_address(folder)
    check_may_contact(site, folder, "look")
    sheet = read_json(folder / "sheet.json") or {}
    look = {"site": site, "stamp": _stamp(_now()), "test": options.get("test_hosts") is not None,
            "visit_version": VISIT_VERSION, "system": this_system(), "browser": None,
            "address": address, "home": None, "home_status": None, "problem": "the look did not finish", "notes": [],
            "blocked": False, "robots_forbids": False,
            "robots": [], "banners": [], "opened": [], "screens": [], "notice": None, "failures": [], "undecided": []}
    earlier, pictures, visits, found, clock = read_looks(folder), {}, [], None, _Clock()
    entry = {"stamp": look["stamp"], "day": _today(), "contact": True, "reached_sheet": False,
             "problem": look["problem"], "own_failure": None, "robots_forbids": False, "settings_opened": []}
    # Written down before the visit: a look that is cut off was still a visit.
    write_json(folder / "looks.json", {"looks": [*earlier, entry]})
    try:
        with Visit(address, **options) as visit:
            visits.append(visit)  # from here on the website is contacted
            look["robots"].append(robots.read(visit, robots.origin(address)))
        problem = _robots_problem(look["robots"], address)
        if not problem:
            time.sleep(pause)
            with Visit(address, sheet.get("domains", {}).get("own"), **options) as visit:
                visits.append(visit)
                problem = _look(visit, address, folder, sheet, pictures, look)
            look["browser"] = visit.record["browser"]
            look["notes"] += visit.record["problems"]
        look["problem"] = problem
    except ChoiceFailed as e:
        look["problem"] = str(e)
    except Error as e:
        look["problem"] = "browser error: " + e.message.splitlines()[0].split(" at http")[0]
    except Exception as e:  # noqa: BLE001 - our own error, or our own refusal; raised again below
        look["problem"], found = f"stopped: {type(e).__name__}", PROGRAM
        raise
    finally:
        look["robots_forbids"] = look["robots_forbids"] or look["problem"] == FORBIDDEN
        if look["problem"]:
            found = found or next(filter(None, (attempts.cause(v.record, 0) for v in visits)), None)
            found = found or (SLEEP if abs(clock.gap()) > CLOCK_GAP_SECONDS else None)
            entry["own_failure"] = attempts.own_failure_of_look(found, look)
        entry.update(contact=bool(visits), problem=look["problem"], reached_sheet=look["problem"] is None,
                     robots_forbids=look["robots_forbids"], settings_opened=[o["label"] for o in look["opened"] if o["picture"]])
        write_json(folder / "looks.json", {"looks": [*earlier, entry]})
        _keep(folder, look, pictures, any(e["reached_sheet"] for e in earlier))
    close_if_used_up(site, folder)
    return look


def _keep(folder: Path, look: dict, pictures: dict, have_one: bool) -> None:
    """A look that did not get through never replaces one that did."""
    if look["problem"] and have_one:
        return
    for old in folder.glob("look-*.png"):
        old.unlink()
    for name, png in pictures.items() if not look["problem"] else ():
        (folder / name).write_bytes(png)
    write_json(folder / "look.json", look)


FORBIDDEN = "robots.txt does not allow this page"


def _robots_problem(found: list[dict], address: str) -> str | None:
    """None if this page may be opened."""
    mine = next(r for r in found if r["origin"] == robots.origin(address))
    if robots.allows(mine, address):
        return None
    return "robots.txt is not readable" if mine["result"] == robots.NOT_READABLE else FORBIDDEN


def _look(visit, address, folder, sheet, pictures, look) -> str | None:
    """Fills the look. Returns what stands in the way of a sheet, or None."""
    page = visit.open(address)
    look["home_status"], look["blocked"] = page["status"], bool(visit.record["blocks"])
    if visit.record["blocks"]:
        return "the website blocked the visit: " + visit.record["blocks"][0]["sign"]
    if not _loaded(page):
        return "the home page did not load"
    look["home"] = home = visit.page.url
    visit.domains = SiteDomains(home, visit.domains.confirmed)  # it may have led to another domain
    pictures["look-page.png"] = visit.page.screenshot(animations="disabled", scale="css")
    # Pictures first: they show the first screen, before any scroll.
    look["banners"] = [_shown(b, pictures, f"look-banner-{i}.png") for i, b in enumerate(find(visit))]
    seen = observe(visit)
    if not seen["stable"]:
        look["notes"].append("the banner changed when the page was scrolled")
    if not seen["scrolled"]["bottom"] or not seen["scrolled"]["pixels"]:
        look["notes"].append("the page did not move when scrolled, or it has no end; please compare it with the picture")

    for control in _settings_to_open(sheet):
        _open_settings(visit, sheet["banner"], control, pictures, look)
        visit.open(address)  # as it arrives: for the next control, and for the links

    wanted = with_pdf_texts(sheet["notice"], folder) if sheet.get("notice") else _guess(propose(visit))
    visit.close_evidence()
    pages = [p["address"] for p in wanted["parts"] if not p.get("pdf_text_file")]
    missing = {robots.origin(a) for a in [home, *pages]} - {r["origin"] for r in look["robots"]}
    for where in sorted(missing):
        look["robots"].append(robots.read(visit, where))
    if missing:
        visit.open(address)
    for a in [home, *pages]:
        problem = _robots_problem(look["robots"], a)
        if problem:
            look["robots_forbids"] = problem == FORBIDDEN
            look["notes"].append(f"{'home page' if a == home else 'privacy page'}: {problem}; the notice was not read")
            wanted = None
            break
    if wanted:
        look["notice"] = read_notice(visit, wanted)
    else:
        look["notice"] = {"result": "incomplete", "reasons": ["not read"], "parts": [], "blocks": [], "proposed": propose(visit)}

    record = visit.record
    look["failures"] = _failures([record])
    decided = {"home": home, "domains": {"own": visit.domains.confirmed, "outside": []}}
    look["undecided"] = undecided_domains(decided, [record])
    if not all(w["settled"] for w in record["settling"] + record["reading"]["settling"]):
        look["notes"].append("a page did not settle within the time limit")
    look["notes"] += [f"sign of a block: {b['sign']}" for b in record["blocks"] if not b["page"].endswith("/robots.txt")]
    return None


def _settings_to_open(sheet: dict) -> list[dict]:
    """What Nick has asked for; or, on a later attempt, what he has needed before."""
    banner = sheet.get("banner") or {}
    opened = banner.get("opened") or []
    return sheet.get("follow") or [c for c in banner.get("controls") or [] if norm(c["label"]) in opened]


def _shown(banner, pictures: dict | None = None, name: str | None = None) -> dict:
    if name:
        pictures[name] = banner.picture()
    return {**banner.facts(), "picture": name}


def _open_settings(visit, banner: dict, control: dict, pictures: dict, look: dict) -> None:
    """Shows Nick the whole window, too: he sees what the program may not find."""
    opened = {**control, "problem": None, "picture": None}
    look["opened"].append(opened)
    try:
        boxes = follow(visit, banner, control)
    except (ChoiceFailed, SheetError) as e:
        opened["problem"] = str(e)
        return
    opened.update(picture=f"look-settings-{len(look['opened']) - 1}.png")
    pictures[opened["picture"]] = visit.page.screenshot(animations="disabled", scale="css")
    first = _signature(banner["controls"])  # the first screen may still stand behind the settings
    look["screens"] += [{"steps": [control], **_shown(b)} for b in boxes if _signature(b.controls) != first]


def _guess(links: list[dict]) -> dict:
    """What the first look reads: the likeliest privacy page. Nick decides."""
    best = next((link for link in links if link["about"] in NOTICE_LIKE), None)
    return {"present": bool(best), "parts": [{"address": best["address"]}] if best else [], "declined": []}


def _failures(records) -> list[dict]:
    """Scripts and frames that did not load, each address once. robots.txt is
    left out: it is fetched by us, not by the page."""
    found = {}
    for r in records:
        for f in r["not_loaded"] + r["reading"]["not_loaded"]:
            if not f["address"].endswith("/robots.txt"):
                found.setdefault(f["address"], f)
    return list(found.values())


def what_to_answer(folder: Path) -> dict:
    """Everything the sheet has to ask about: what the look saw, and what the
    captures with the same look saw in addition."""
    look = read_json(folder / "look.json")
    if look is None:
        raise NotReady("look at the site first")
    if look["problem"]:
        raise NotReady(f"the last look did not get through: {look['problem']}")
    points = {"look": look, "captures": captures_of(folder, look["stamp"]), "notices": [look["notice"]],
              "failures": look["failures"], "undecided": look["undecided"]}
    for _, record in points["captures"]:
        records = [v["record"] for v in record["visits"].values() if "record" in v]
        points["notices"] = points["notices"] + [r["notice"] for r in records if "notice" in r]
        known = {f["address"] for f in points["failures"]}
        points["failures"] = points["failures"] + [f for f in _failures(records) if f["address"] not in known]
        points["undecided"] = sorted({*points["undecided"], *undecided_domains(record["sheet"], records)})
    return points


def captures_of(folder: Path, look: str) -> list[tuple[Path, dict]]:
    """The captures that were made with the sheet of this look."""
    files = sorted((folder / "captures").glob("*.json"))
    return [(f, r) for f, r in ((f, read_json(f)) for f in files) if r["sheet"].get("look") == look]


LATER = ("notice", "domains", "known_failures", "other_failures")  # the answers that can settle a capture


def answer_captures(site: str, folder: Path, sheet: dict) -> list[str]:
    """Nick's later answers on the captures that exist (conditions 9, 10 and 11).
    What was recorded stays; what an answer changes is kept as it was before, too.
    Returns one line per capture that was changed."""
    told = []
    for path, record in captures_of(folder, sheet["look"]):
        before = {k: record["sheet"].get(k) for k in LATER}
        after = {k: sheet.get(k) for k in LATER}
        if before == after and attempts.result_of_capture(record) != attempts.WAITING:
            continue
        seen = {n: v["record"] for n, v in record["visits"].items() if "record" in v}
        notice = seen.get(BEFORE, {}).get("notice")
        record.setdefault("later_answers", []).append(
            {"at": _now().isoformat(timespec="seconds"), "answers_before": before, "notice_before": notice, "verdict_before": record["verdict"]})
        record["sheet"].update(after)
        if notice:
            seen[BEFORE]["notice"] = decide(notice, with_pdf_texts(sheet["notice"], folder))
        domains = SiteDomains(sheet["home"], sheet["domains"]["own"])
        for r in (r for visit in seen.values() for r in visit["requests"]):
            r["domain"] = domains.kind(r["host"])
        record["verdict"] = judge(record)
        write_json(path, record)
        told.append(f"the capture {path.stem} is now {'COMPLETE' if record['verdict']['whole']['complete'] else 'INCOMPLETE'}")
    if close_if_used_up(site, folder):
        told.append("the attempts are used up, so the site is recorded as missing")
    return told


# --- the capture ---

def check_ready(site: str, folder: Path) -> dict:
    """The confirmed sheet, or NotReady."""
    check_may_contact(site, folder, "capture")
    look, sheet = read_json(folder / "look.json"), read_json(folder / "sheet.json")
    if look is None or sheet is None or not sheet["confirmed_at"]:
        raise NotReady("the look sheet is not confirmed")
    if sheet["look"] != look["stamp"] or look["problem"]:
        raise NotReady("there was a new look after the sheet was confirmed; confirm the sheet again")
    if read_address(folder) != look["address"]:
        raise NotReady("the address has changed since the look; look again")
    try:
        check_sheet(sheet["banner"])
        check_notice_sheet(sheet["notice"])
    except SheetError as e:
        raise NotReady(f"the look sheet cannot be used: {e}")
    if not any(entry["stamp"] == look["stamp"] and entry["day"] == _today() for entry in read_looks(folder)):
        raise NotReady("the look is from another day; each attempt day starts with a fresh look")
    return sheet


def capture_site(site: str, folder: Path, pause: float = PAUSE_SECONDS, **options) -> tuple[Path, dict]:
    """All visits of one capture. Returns the file and the record."""
    refuse_if_key_file_named()
    sheet = check_ready(site, folder)
    started = _now()
    path = folder / "captures" / f"{_stamp(started)}.json"
    record = {
        "site": site, "captured_at": started.isoformat(timespec="seconds"), "day": _today(), "harness_version": VISIT_VERSION,
        "test": options.get("test_hosts") is not None, "system": this_system(), "browser": None,
        "looks": read_looks(folder), "sheet": sheet, "robots": [], "visits": {}, "banner": None, "finished": False, "own_failure": None, "contact": False, "problems": [],
        # In words of its own, because judging comes only at the very end.
        "verdict": {n: {"complete": False, "open": [{"condition": 12, "name": "no technical failure",
                                                     "why": "the capture did not run to the end"}]}
                    for n in ("whole", BEFORE)},
    }
    write_json(path, record)
    try:
        _all_visits(record, path, folder, pause, options)
        record["finished"] = True
    except (Error, ChoiceFailed, SheetError) as e:
        record["problems"].append(f"stopped: {type(e).__name__}")
        if not record["contact"]:
            raise NotReady("Chrome could not be started, so the website was not contacted")
    except Exception as e:  # our own error, or our own refusal
        record["problems"].append(f"stopped: {type(e).__name__}")
        record["own_failure"] = PROGRAM
        raise
    except BaseException as e:
        record["problems"].append(f"stopped: {type(e).__name__}")
        raise
    finally:
        if record["contact"]:
            record["verdict"] = judge(record)
            write_json(path, record)
        else:
            path.unlink()  # nothing was opened: this was no capture
    close_if_used_up(site, folder)
    return path, record


def _all_visits(record, path, folder, pause, options):
    sheet = record["sheet"]
    home, notice = sheet["home"], with_pdf_texts(sheet["notice"], folder)
    second = second_page(sheet["notice"], home, SiteDomains(home, sheet["domains"]["own"]))

    # Every page is asked for before any is opened. A copied PDF is not opened.
    pages = list(dict.fromkeys([home, second, *(p["address"] for p in notice["parts"] if not p.get("pdf_text_file"))]))
    visit, clock = Visit(home, **options), _Clock()
    with visit:
        record["contact"] = True
        for where in dict.fromkeys(map(robots.origin, pages)):
            found = robots.read(visit, where)
            record["robots"].append(
                {**found, "allows": {a: robots.allows(found, a) for a in pages if robots.origin(a) == where}})
    record["browser"] = visit.record["browser"]
    record["own_failure"] = attempts.cause(visit.record, clock.gap())
    if not all(all(r["allows"].values()) for r in record["robots"]):
        return

    for name in VISITS:
        impossible = why_not_made(sheet["banner"], name)
        if impossible:
            record["visits"][name] = {"not_made": impossible}
            continue
        time.sleep(pause)
        _one_visit(record, name, home, second, notice, path, options)
        write_json(path, record)
        if name == BEFORE and {o["condition"] for o in judge(record)[BEFORE]["open"]} & set(STOP_AT):
            return


def _one_visit(record, name, home, second, notice, path, options):
    sheet = record["sheet"]
    visit = Visit(home, sheet["domains"]["own"], **options)
    entry = {"started": _now().isoformat(), "ended": None, "clock_gap_seconds": None, "own_failure": None, "record": visit.record}
    record["visits"][name] = entry
    clock = _Clock()
    try:
        with visit:
            page = visit.open(home)
            if not _loaded(page) or visit.record["blocks"]:
                return
            if name != BEFORE:
                choose(visit, sheet["banner"], ACTIONS[name], second)
                return
            seen = check_without_choice(visit, sheet["banner"])
            if not seen["as_confirmed"]:
                return
            record["banner"] = {"present": sheet["banner"]["present"]}
            if seen["banner"]:
                shot = path.with_name(f"{path.stem}-banner.png")
                shot.write_bytes(seen["picture"])
                record["banner"].update(text=seen["banner"]["text"], controls=seen["banner"]["controls"],
                                        screenshot_file=shot.name,
                                        screenshot_sha256=hashlib.sha256(seen["picture"]).hexdigest())
            read_notice(visit, notice)
    except (Error, ChoiceFailed, SheetError):
        raise  # the page or the website, not the program
    except Exception:
        entry["own_failure"] = PROGRAM  # so that what this visit lacks is not held against the website
        raise
    finally:
        entry["ended"] = _now().isoformat()
        entry["clock_gap_seconds"] = clock.gap()
        entry["own_failure"] = entry["own_failure"] or attempts.cause(visit.record, entry["clock_gap_seconds"])


# --- commands ---

def _tell(record: dict) -> None:
    for name, words in (("whole", "the whole capture"), (BEFORE, "before a choice alone")):
        verdict = record["verdict"][name]
        print(f"  {words}: {'COMPLETE' if verdict['complete'] else 'INCOMPLETE'}")
        for o in verdict["open"] if name == "whole" else []:
            print(f"    {o['condition']:>2}. {o['name']}: {o['why']}")
    for name, entry in record["visits"].items():
        if "not_made" in entry:
            print(f"  {name}: not made, {entry['not_made']}")


def _tell_attempts(site: str, folder: Path) -> None:
    now, missing = stand_of(site, folder), read_json(folder / MISSING)
    print(f"  attempts: {now['attempts']} of {attempts.ATTEMPTS}; days of contact: {now['contact_days']} of {attempts.CONTACT_DAYS}")
    for cause in now["days"].get(_today(), {}).get("own_failures", []):
        print(f"  a failure on our side, which does not count: {attempts.OWN_FAILURES[cause]}")
    if missing:
        print(f"  recorded as a missing site: {REASONS[missing['reason']]}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Capture a real website, one step at a time.")
    parser.add_argument("step", choices=["look", "sheet", "capture", "compare", "gate", "missing"])
    parser.add_argument("site", help="its name, e.g. practice-01; never its address")
    parser.add_argument("--reason", help="missing: " + ", ".join(BY_HAND))
    parser.add_argument("--note", default="", help="missing: a note beside the reason")
    parser.add_argument("--redo", metavar="REASON", help="gate: fill in page 1 again, as long as page 2 has not been opened")
    args = parser.parse_args(argv)
    try:
        folder = folder_of(args.site)
        if args.step == "look":
            look = look_site(args.site, folder)
            print(f"{args.site}  ·  " + (f"the look did not get through: {look['problem']}" if look["problem"]
                                         else "looked at; next: the sheet"))
            _tell_attempts(args.site, folder)
            return int(bool(look["problem"]))
        if args.step == "sheet":
            from src.real.sheets import serve
            print(f"{args.site}  ·  {serve(args.site, folder)}")
            return 0
        if args.step == "compare":
            from src.real.differences import compare_last_two
            print(f"{args.site}  ·  {compare_last_two(folder)}")
            return 0
        if args.step == "gate":
            from src.real.gate import serve_gate
            print(f"{args.site}  ·  {serve_gate(args.site, folder, redo=args.redo)}")
            return 0
        if args.step == "missing":
            missing_by_hand(args.site, folder, args.reason, args.note.strip())
            print(f"{args.site}  ·  recorded as missing")
            return 0
        path, record = capture_site(args.site, folder)
        print(f"{args.site}  ·  capture {path.stem}, number {len(list(path.parent.glob('*.json')))} of this site")
        _tell(record)
        _tell_attempts(args.site, folder)
        return int(not record["verdict"]["whole"]["complete"])
    except (NotReady, VisitRefused) as e:
        print(f"{args.site}  ·  NOT STARTED: {e}")
        return 1


if __name__ == "__main__":
    # Not main() of this file directly: started as a program, this file is a second
    # copy of the module, and its NotReady is not the one sheets.py raises.
    from src.real.capture import main as start
    sys.exit(start())
