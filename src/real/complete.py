"""Is a capture of a real website complete? The twelve conditions, and nothing else.

    judge(record)  ->  {"whole": {"complete": False, "open": [...]},
                        "before_choice": {...}}

Two verdicts: for the whole capture, and for the visit before a choice alone
(the plan's fallback needs the second one). "open" lists every condition that
is not met: its number, its name and why.

A capture is incomplete until every condition is shown to be met. So a missing
fact, or an error while checking, counts against it and never for it.
The reasons name no address: they are also printed in the terminal.
"""
from datetime import datetime

from src.real.banner import _loaded
from src.real.domains import SiteDomains
from src.real.notice import NO_PAGE, READ, _key
from src.real.robots import NOT_READABLE
from src.real.visit import _place

BEFORE, REJECT, ACCEPT = "before_choice", "after_reject", "after_accept"
VISITS = (BEFORE, REJECT, ACCEPT)
ACTIONS = {REJECT: "reject", ACCEPT: "accept"}
TITLES = {BEFORE: "before a choice", REJECT: "after Reject", ACCEPT: "after Accept"}
LONGEST_MINUTES = 60
CLOCK_GAP_SECONDS = 5


def why_not_made(banner: dict, visit: str) -> str | None:
    """The fact about the site that makes this visit impossible, or None."""
    if visit == BEFORE:
        return None
    if not banner["present"]:
        return "no banner"
    return None if banner[ACTIONS[visit]] else f"no way to {ACTIONS[visit]} was offered"


def judge(record: dict) -> dict:
    return {"whole": _verdict(record, VISITS), BEFORE: _verdict(record, (BEFORE,))}


def is_complete(record: dict) -> bool:
    """Judged again: neither an edited file nor older rules can pass."""
    return judge(record)["whole"]["complete"] and record["verdict"]["whole"]["complete"]


def _verdict(record: dict, names: tuple) -> dict:
    found = []
    for number, (title, check) in enumerate(CONDITIONS, 1):
        try:
            reasons = check(record, names)
        except KeyError:
            reasons = ["nothing was recorded for this"]
        except Exception as e:  # noqa: BLE001 - what cannot be checked is not met
            reasons = [f"could not be checked ({type(e).__name__})"]
        found += [{"condition": number, "name": title, "why": why} for why in dict.fromkeys(reasons)]
    return {"complete": not found, "open": found}


def _made(record: dict, names: tuple) -> dict:
    """The visits that took place: {name: what the visit recorded}."""
    return {n: record["visits"][n]["record"] for n in names if "record" in record["visits"].get(n, {})}


# --- the conditions, in the order of the plan (question 7) ---

def robots(record, names):
    found = record["robots"]
    if not found:
        return ["robots.txt was not read"]
    reasons = ["robots.txt is not readable" for r in found if r["result"] == NOT_READABLE]
    if not reasons and not all(r["allows"] and all(r["allows"].values()) for r in found):
        reasons.append("robots.txt does not allow a page")
    return reasons


def home_page(record, names):
    reasons = []
    for name, seen in _made(record, names).items():
        first = seen["pages"][0] if seen["pages"] else None
        if first is None or not _loaded(first):
            reasons.append(f"{TITLES[name]}: the home page did not load")
        elif _key(first["arrived"]) != _key(_place(record["sheet"]["home"])):
            reasons.append(f"{TITLES[name]}: the website sent the visit to another address")
    return reasons


def not_blocked(record, names):
    return [f"{TITLES[name]}: {b['sign']}" for name, seen in _made(record, names).items() for b in seen["blocks"]]


def banner_as_confirmed(record, names):
    if not record["sheet"]["confirmed_at"]:
        return ["the look sheet is not confirmed"]
    checks = record["visits"][BEFORE]["record"]["banner_checks"]
    return [] if checks and checks[0]["as_confirmed"] else ["the banner is not the one on the look sheet"]


def banner_the_same_everywhere(record, names):
    reasons = []
    for name, seen in _made(record, names).items():
        checks = seen["banner_checks"]
        if len(checks) != 2 or not all(c["as_confirmed"] for c in checks):  # before and after the scroll
            reasons.append(f"{TITLES[name]}: the banner was not as confirmed the whole time")
    return reasons


def every_visit(record, names):
    reasons = []
    for name in names:
        entry, impossible = record["visits"].get(name, {}), why_not_made(record["sheet"]["banner"], name)
        if impossible:
            if entry.get("not_made") != impossible or "record" in entry:
                reasons.append(f"{TITLES[name]}: should be recorded as not made")
        elif "record" not in entry:
            reasons.append(f"{TITLES[name]}: the visit is missing")
    return reasons


def choice_verified(record, names):
    reasons = []
    for name, seen in _made(record, names).items():
        choice = seen.get("choice") or {}
        if name != BEFORE and (choice.get("result"), choice.get("state")) != ("made", name):
            reasons.append(f"{TITLES[name]}: {choice.get('reason') or 'no choice was recorded'}")
    return reasons


def settled(record, names):
    reasons = []
    for name, seen in _made(record, names).items():
        waits = seen["settling"] + seen["reading"]["settling"]
        if not waits or not all(w["settled"] for w in waits):
            reasons.append(f"{TITLES[name]}: a page did not settle within the time limit")
    return reasons


def everything_loaded(record, names):
    known, reasons = set(record["sheet"]["known_failures"]), []
    for name, seen in _made(record, names).items():
        failed = {f["address"] for f in seen["not_loaded"] + seen["reading"]["not_loaded"]} - known
        if failed:
            reasons.append(f"{TITLES[name]}: {len(failed)} script(s) or frame(s) did not load")
    return reasons


def notice_read(record, names):
    notice = record["visits"][BEFORE]["record"]["notice"]
    wanted = READ if record["sheet"]["notice"]["present"] else NO_PAGE
    return [] if notice["result"] == wanted else notice["reasons"] or ["the notice was not read"]


def domains_decided(record, names):
    left = undecided_domains(record["sheet"], _made(record, names).values())
    return [f"{len(left)} domain(s) that look like the municipality's own are undecided"] if left else []


def no_technical_failure(record, names):
    reasons = [] if set(names) == {BEFORE} or record["finished"] else ["the capture did not run to the end"]
    times = []
    for name, seen in _made(record, names).items():
        entry = record["visits"][name]
        reasons += [f"{TITLES[name]}: {p}" for p in seen["problems"]]
        if not seen["profile_deleted"]:
            reasons.append(f"{TITLES[name]}: the visit was not closed properly")
        if abs(entry["clock_gap_seconds"]) > CLOCK_GAP_SECONDS:
            reasons.append(f"{TITLES[name]}: the computer slept, or its clock was changed")
        times += [datetime.fromisoformat(entry["started"]), datetime.fromisoformat(entry["ended"])]
    if not times:
        reasons.append("no visit took place")
    elif (max(times) - min(times)).total_seconds() > LONGEST_MINUTES * 60:
        reasons.append(f"the visits took more than {LONGEST_MINUTES} minutes")
    return reasons


CONDITIONS = [
    ("robots.txt allows the pages", robots),
    ("the home page loaded on the expected address", home_page),
    ("the website did not block the visit", not_blocked),
    ("the look sheet is confirmed and the banner is the same", banner_as_confirmed),
    ("the banner was the same in every visit", banner_the_same_everywhere),
    ("every possible visit was made", every_visit),
    ("the choice was made and verified", choice_verified),
    ("every page settled", settled),
    ("every script and frame loaded", everything_loaded),
    ("the privacy text is complete", notice_read),
    ("every similar domain is decided", domains_decided),
    ("no technical failure", no_technical_failure),
]


def undecided_domains(sheet: dict, records) -> list[str]:
    """Outside domains with a name like the municipality's that Nick has not
    decided on. Cookies count too: a domain may set one without a request."""
    domains = SiteDomains(sheet["home"], sheet["domains"]["own"])
    hosts = {r["host"] for seen in records for r in seen["requests"]}
    hosts |= {c["domain"].lstrip(".") for seen in records for c in seen["cookies"]}
    return [d for d in domains.undecided(hosts) if d not in sheet["domains"]["outside"]]
