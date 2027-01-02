"""Capture a real website: look, confirm the sheet, capture.

Usage, from the repository root, one site at a time:
    python -m src.real.capture look practice-01      one visit; clicks nothing
    python -m src.real.capture sheet practice-01     Nick answers the look sheet
    python -m src.real.capture capture practice-01   up to three visits, then the verdict
    python -m src.real.capture compare practice-01   the last two captures (differences.py)
    python -m src.real.capture gate practice-01      a capture and Nick's own browser (gate.py)
    python -m src.real.capture missing practice-01 --reason "..."   it cannot be captured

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

Looks (Nick's decisions). A site gets one look, and at most one more in total, only
with --again. The second look may press the controls that open the banner's settings
and nothing else. A look that was blocked or did not load is not counted as one of
the two; it may be repeated on another day, three such days at most.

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
from src.real import robots
from src.real.banner import ChoiceFailed, SheetError, _loaded, _signature, check_sheet, check_without_choice, choose, find, follow, observe
from src.real.complete import ACTIONS, BEFORE, VISITS, judge, undecided_domains, why_not_made
from src.real.domains import SiteDomains
from src.real.notice import NOTICE_LIKE, check_notice_sheet, propose, read_notice, second_page
from src.real.visit import VISIT_VERSION, Visit, VisitRefused, refuse_if_key_file_named, this_system

PAUSE_SECONDS = 30  # between two visits, to be no burden for the website
NAME = re.compile(r"(practice|gate|sample)-\d{2,3}")
# After these conditions have failed in the first visit, more visits are pointless.
STOP_AT = (1, 2, 3, 4, 5)
FAILED_LOOKS = 3  # on separate days
MISSING = "missing.json"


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


def record_missing(site: str, folder: Path, reason: str, capture: str | None = None) -> None:
    """The site cannot be captured and is counted as missing, with its reason."""
    if (folder / MISSING).is_file():
        raise NotReady("this site is already recorded as missing")
    write_json(folder / MISSING, {"site": site, "recorded_at": _now().isoformat(timespec="seconds"), "reason": reason,
                                  "capture": capture, "looks": read_looks(folder)})


def _refuse_if_missing(folder: Path) -> None:
    if (folder / MISSING).is_file():
        raise NotReady("this site is recorded as missing; it is not visited again")


# --- the look ---

def read_looks(folder: Path) -> list[dict]:
    return (read_json(folder / "looks.json") or {"looks": []})["looks"]


def second_look_used(looks: list[dict]) -> bool:
    return any(entry["second"] and entry["reached_sheet"] for entry in looks)


def check_may_look(folder: Path, again: bool) -> None:
    _refuse_if_missing(folder)
    looks = read_looks(folder)
    failed = [entry for entry in looks if not entry["reached_sheet"]]
    if second_look_used(looks):
        raise NotReady("the second look has been used; a site gets no further look")
    if any(entry["reached_sheet"] for entry in looks) and not again:
        raise NotReady("this site has been looked at. One more visit is possible, the second and last look; "
                       "if you want it, add --again")
    if again and len(failed) == len(looks):
        raise NotReady("no look has got through yet, so this would not be the second look; leave out --again")
    if len(failed) >= FAILED_LOOKS:
        raise NotReady(f"{FAILED_LOOKS} looks did not get through; no further attempt. Record the site as missing")
    if any(entry["day"] == _today() for entry in failed):
        raise NotReady("a look did not get through today; the next attempt must be on another day")


def look_site(site: str, folder: Path, again: bool = False, pause: float = PAUSE_SECONDS, **options) -> dict:
    """One visit that shows Nick what there is. Presses nothing, except that the
    second look opens the settings he asked for. options go to Visit."""
    refuse_if_key_file_named()
    address = read_address(folder)
    check_may_look(folder, again)
    sheet = read_json(folder / "sheet.json") or {}
    look = {"site": site, "stamp": _stamp(_now()), "test": options.get("test_hosts") is not None,
            "visit_version": VISIT_VERSION, "system": this_system(), "browser": None,
            "address": address, "home": None, "problem": "the look did not finish", "notes": [],
            "robots": [], "banners": [], "opened": [], "screens": [], "notice": None, "failures": [], "undecided": []}
    earlier, pictures = read_looks(folder), {}
    entry = {"stamp": look["stamp"], "day": _today(), "second": again, "reached_sheet": False,
             "problem": look["problem"], "settings_opened": []}
    # Written down before the visit: a look that is cut off was still a visit.
    write_json(folder / "looks.json", {"looks": [*earlier, entry]})
    try:
        with Visit(address, **options) as visit:
            look["robots"].append(robots.read(visit, robots.origin(address)))
        problem = _robots_problem(look["robots"], address)
        if not problem:
            time.sleep(pause)
            with Visit(address, sheet.get("domains", {}).get("own"), **options) as visit:
                problem = _look(visit, address, folder, sheet if again else {}, pictures, look)
            look["browser"] = visit.record["browser"]
            look["notes"] += visit.record["problems"]
        look["problem"] = problem
    except VisitRefused:
        write_json(folder / "looks.json", {"looks": earlier})  # refused by us, not by the website
        raise
    except ChoiceFailed as e:
        look["problem"] = str(e)
    except Error as e:
        look["problem"] = "browser error: " + e.message.splitlines()[0].split(" at http")[0]
    finally:
        if read_looks(folder) != earlier:
            entry.update(problem=look["problem"], reached_sheet=look["problem"] is None,
                         settings_opened=[o["label"] for o in look["opened"] if o["picture"]])
            write_json(folder / "looks.json", {"looks": [*earlier, entry]})
            _keep(folder, look, pictures, any(e["reached_sheet"] for e in earlier))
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


def _robots_problem(found: list[dict], address: str) -> str | None:
    """None if this page may be opened."""
    mine = next(r for r in found if r["origin"] == robots.origin(address))
    if robots.allows(mine, address):
        return None
    return "robots.txt is not readable" if mine["result"] == robots.NOT_READABLE else "robots.txt does not allow this page"


def _look(visit, address, folder, sheet, pictures, look) -> str | None:
    """Fills the look. Returns what stands in the way of a sheet, or None."""
    page = visit.open(address)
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

    for control in sheet.get("follow") or []:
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
    """Everything the sheet has to ask about: what the look saw, and what the last
    capture with the same look saw in addition."""
    look = read_json(folder / "look.json")
    if look is None:
        raise NotReady("look at the site first")
    if look["problem"]:
        raise NotReady(f"the last look did not get through: {look['problem']}")
    points = {"look": look, "second_look_used": second_look_used(read_looks(folder)), "notices": [look["notice"]], "failures": look["failures"], "undecided": look["undecided"]}
    last = last_capture(folder)
    if last and last[1]["sheet"]["look"] == look["stamp"]:
        records = [v["record"] for v in last[1]["visits"].values() if "record" in v]
        points["notices"] += [r["notice"] for r in records if "notice" in r]
        known = {f["address"] for f in look["failures"]}
        points["failures"] = look["failures"] + [f for f in _failures(records) if f["address"] not in known]
        points["undecided"] = sorted({*look["undecided"], *undecided_domains(last[1]["sheet"], records)})
    return points


# --- the capture ---

def check_ready(folder: Path) -> dict:
    """The confirmed sheet, or NotReady."""
    _refuse_if_missing(folder)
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
    return sheet


def capture_site(site: str, folder: Path, pause: float = PAUSE_SECONDS, **options) -> tuple[Path, dict]:
    """All visits of one capture. Returns the file and the record."""
    refuse_if_key_file_named()
    sheet = check_ready(folder)
    started = _now()
    path = folder / "captures" / f"{_stamp(started)}.json"
    record = {
        "site": site, "captured_at": started.isoformat(timespec="seconds"), "harness_version": VISIT_VERSION,
        "test": options.get("test_hosts") is not None, "system": this_system(), "browser": None,
        "looks": read_looks(folder), "sheet": sheet, "robots": [], "visits": {}, "banner": None, "finished": False, "problems": [],
        # In words of its own, because judging comes only at the very end.
        "verdict": {n: {"complete": False, "open": [{"condition": 12, "name": "no technical failure",
                                                     "why": "the capture did not run to the end"}]}
                    for n in ("whole", BEFORE)},
    }
    write_json(path, record)
    try:
        _all_visits(record, path, folder, pause, options)
        record["finished"] = True
    except VisitRefused:
        if not record["robots"]:
            path.unlink()  # refused before anything was opened: this was no capture
        raise
    except (Error, ChoiceFailed, SheetError) as e:
        record["problems"].append(f"stopped: {type(e).__name__}")
    except BaseException as e:
        record["problems"].append(f"stopped: {type(e).__name__}")
        raise
    finally:
        if path.exists():
            record["verdict"] = judge(record)
            write_json(path, record)
    if _banner_changed(record) and second_look_used(record["looks"]):
        record_missing(site, folder, "the banner changed again after the second look had been used", path.stem)
    return path, record


def _banner_changed(record: dict) -> bool:
    """On a page that loaded and was not blocked, the first screen offered other
    controls than the sheet. Not: a banner that only vanished on scrolling."""
    seen = record["visits"].get(BEFORE, {}).get("record")
    return bool(seen and seen["banner_checks"] and seen["banner_checks"][0].get("changed"))


def _all_visits(record, path, folder, pause, options):
    sheet = record["sheet"]
    home, notice = sheet["home"], with_pdf_texts(sheet["notice"], folder)
    second = second_page(sheet["notice"], home, SiteDomains(home, sheet["domains"]["own"]))

    # Every page is asked for before any is opened. A copied PDF is not opened.
    pages = list(dict.fromkeys([home, second, *(p["address"] for p in notice["parts"] if not p.get("pdf_text_file"))]))
    with Visit(home, **options) as visit:
        for where in dict.fromkeys(map(robots.origin, pages)):
            found = robots.read(visit, where)
            record["robots"].append(
                {**found, "allows": {a: robots.allows(found, a) for a in pages if robots.origin(a) == where}})
    record["browser"] = visit.record["browser"]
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
    entry = {"started": _now().isoformat(), "ended": None, "clock_gap_seconds": None, "record": visit.record}
    record["visits"][name] = entry
    wall, steady = time.time(), time.monotonic()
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
    finally:
        entry["ended"] = _now().isoformat()
        # On a Mac the steady clock stands still while the computer sleeps, the
        # clock on the wall does not. Waiting times would then be wrong.
        entry["clock_gap_seconds"] = round((time.time() - wall) - (time.monotonic() - steady), 1)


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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Capture a real website, one step at a time.")
    parser.add_argument("step", choices=["look", "sheet", "capture", "compare", "gate", "missing"])
    parser.add_argument("site", help="its name, e.g. practice-01; never its address")
    parser.add_argument("--again", action="store_true", help="look: the second and last look at this site")
    parser.add_argument("--reason", help="missing: why the site cannot be captured")
    args = parser.parse_args(argv)
    try:
        folder = folder_of(args.site)
        if args.step == "look":
            look = look_site(args.site, folder, args.again)
            print(f"{args.site}  ·  " + (f"the look did not get through: {look['problem']}" if look["problem"]
                                         else "looked at; next: the sheet"))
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
            print(f"{args.site}  ·  {serve_gate(args.site, folder)}")
            return 0
        if args.step == "missing":
            if not (args.reason or "").strip():
                raise NotReady('please give the reason: --reason "..."')
            read_address(folder)  # so that a mistyped name does not become a missing site
            record_missing(args.site, folder, args.reason.strip())
            print(f"{args.site}  ·  recorded as missing")
            return 0
        path, record = capture_site(args.site, folder)
        print(f"{args.site}  ·  capture {path.stem}, number {len(list(path.parent.glob('*.json')))} of this site")
        _tell(record)
        if (folder / MISSING).is_file():
            print("  The banner changed again after the second look: recorded as a missing site.")
        return int(not record["verdict"]["whole"]["complete"])
    except (NotReady, VisitRefused) as e:
        print(f"{args.site}  ·  NOT STARTED: {e}")
        return 1


if __name__ == "__main__":
    # Not main() of this file directly: started as a program, this file is a second
    # copy of the module, and its NotReady is not the one sheets.py raises.
    from src.real.capture import main as start
    sys.exit(start())
