"""How often may a website be contacted? Nick's rules, and nothing else.

    stand(looks, captures, pair, today)  ->  the days so far and what follows from them

An attempt is a day on which the program contacted the site, by a look or by a
capture. Every such day counts by itself; nobody chooses. The one exception is a
failure on our side that the program detects itself (OWN_FAILURES, a fixed list).
After three failed attempts, or five contact days whatever the reasons, the site
is missing.

What a day comes to ("result"):
    complete      a complete capture; at the gate, a complete pair
    failed        something failed and it was not provably our side
    waiting       only Nick's answers are open (conditions 9, 10 and 11). They are
                  given on the capture that exists and need no new visit
    own failure   nothing failed but what is on the list; the day does not count
    unfinished    nothing failed, but there is no complete capture (yet)
A day that is over and stayed unfinished was a failed attempt, too.

Works on what the files say; it reads and writes none itself.
"""
from datetime import datetime, timedelta

from src.real.complete import (BEFORE, CLOCK_GAP_SECONDS, VISITS, banner_the_same_everywhere, choice_verified, everything_loaded,
                               home_page, is_complete, not_blocked, settled, undecided_domains)
from src.real.notice import UNREAD, answerable, open_points
from src.real.robots import NOT_READABLE

ATTEMPTS = 3
CONTACT_DAYS = 5
APART = timedelta(hours=1)  # between the two captures of a pair

CRASH, PROGRAM, SLEEP, CLEANUP = "browser", "program", "sleep", "cleanup"
OWN_FAILURES = {
    CRASH: "Chrome crashed",
    PROGRAM: "the program stopped with an error of its own",
    SLEEP: "the computer slept, or its clock was changed",
    CLEANUP: "Chrome could not be closed properly, or its temporary profile could not be deleted",
}
COMPLETE, FAILED, WAITING, OWN, UNFINISHED = "complete", "failed", "waiting", "own failure", "unfinished"
ANSWERS = {9, 10, 11}  # the conditions Nick can still settle on a capture


# --- whose failure was it? ---

def cause(visit: dict, gap: float) -> str | None:
    """Of one visit: what went wrong on our side, as far as the program can tell.
    A window closed by hand is no crash (see visit.py)."""
    if visit.get("ended") == "closed":
        return None
    if visit.get("ended") == "crashed":
        return CRASH
    if abs(gap) > CLOCK_GAP_SECONDS:
        return SLEEP
    untidy = any(p.startswith("browser did not close properly") for p in visit["problems"])
    return CLEANUP if untidy or not visit["profile_deleted"] else None


def own_failure_of_look(found: str | None, look: dict) -> str | None:
    """found: what went wrong on our side. What the website itself has answered
    counts more: a block stays a block, even if Chrome crashed afterwards."""
    answered = [r["status"] for r in look["robots"] if r["status"] is not None and r["result"] == NOT_READABLE]
    status = look.get("home_status")
    return None if look["blocked"] or look["robots_forbids"] or answered or (status or 0) >= 400 else found


def own_failure_of_capture(record: dict) -> str | None:
    """The same for a capture: a failure is ours only if nothing else failed."""
    visits = {n: v for n, v in record["visits"].items() if "record" in v}
    found = record.get("own_failure") or next((v["own_failure"] for v in visits.values() if v.get("own_failure")), None)
    if not found or any(p in ("stopped: KeyboardInterrupt", "stopped: SystemExit") for p in record["problems"]):
        return None
    sound = tuple(n for n, v in visits.items() if not v.get("own_failure"))
    against = [r for r in record["robots"] if r["status"] is not None and (r["result"] == NOT_READABLE or not all(r["allows"].values()))]
    against += not_blocked(record, VISITS) + [n for n in visits if changed_in(record, n)]
    for condition in (home_page, banner_the_same_everywhere, choice_verified, settled):
        against += condition(record, sound)
    against += [p for n in sound for p in visits[n]["record"]["problems"]]
    return None if against else found


def changed_in(record: dict, name: str) -> bool:
    """On a page that loaded and was not blocked, the first screen offered other
    controls than the sheet. Not: a banner that only vanished on scrolling."""
    checks = record["visits"].get(name, {}).get("record", {}).get("banner_checks") or [{}]
    return bool(checks[0].get("changed"))


# --- is only an answer missing? ---

def open_questions(record: dict) -> bool:
    """Is there something in this capture that Nick has not answered yet?"""
    sheet, seen = record["sheet"], [v["record"] for v in record["visits"].values() if "record" in v]
    failed = {f["address"] for r in seen for f in r["not_loaded"] + r["reading"]["not_loaded"]}
    if failed - set(sheet["known_failures"]) - set(sheet.get("other_failures", [])) or undecided_domains(sheet, seen):
        return True
    return open_points(record["visits"][BEFORE]["record"]["notice"], answered=bool(record.get("later_answers")))


def result_of_capture(record: dict) -> str:
    if is_complete(record):
        return COMPLETE
    if own_failure_of_capture(record):
        return OWN
    still = record["verdict"]["whole"]["open"]
    if {o["condition"] for o in still} <= ANSWERS:
        notice = record["visits"][BEFORE]["record"]["notice"]
        if open_questions(record) and answerable(notice):
            return WAITING
        if {o["condition"] for o in still} == {10} and all(UNREAD in r for r in notice["reasons"]):
            return UNFINISHED  # a page Nick has added must still be read; possible on the same day
    return FAILED


def day_of_capture(record: dict) -> str:
    return record.get("day") or datetime.fromisoformat(record["captured_at"]).astimezone().date().isoformat()


# --- the days ---

def _day(looks: list[dict], captures: list[dict], pair: bool) -> dict:
    results = [(result_of_capture(r), r) for r in captures]
    done = [datetime.fromisoformat(r["captured_at"]) for kind, r in results if kind == COMPLETE]
    kinds = [kind for kind, _ in results] + [OWN if x["own_failure"] else FAILED for x in looks if not x["reached_sheet"]]
    if done and (not pair or (len(done) > 1 and done[-1] - done[-2] >= APART)):
        result = COMPLETE
    else:
        result = next((k for k in (FAILED, WAITING, OWN) if k in kinds), UNFINISHED)
    own = [x["own_failure"] for x in looks if not x["reached_sheet"] and x["own_failure"]]
    own += [own_failure_of_capture(r) for kind, r in results if kind == OWN]
    return {"result": result, "own_failures": own, "looked": any(x["reached_sheet"] for x in looks),
            "changed": any(changed_in(r, n) for r in captures for n in VISITS)}


def stand(looks: list[dict], captures: list[dict], pair: bool, today: str) -> dict:
    """pair: success needs two complete captures of one day, as at the gate."""
    looks = [x for x in looks if x["contact"]]
    names = sorted({x["day"] for x in looks} | {day_of_capture(r) for r in captures})
    days = {d: _day([x for x in looks if x["day"] == d], [r for r in captures if day_of_capture(r) == d], pair) for d in names}
    first = next((d for d in names if days[d]["result"] == COMPLETE), None)
    counted = [d for d in names if days[d]["result"] != OWN]
    failed = [d for d in counted if days[d]["result"] == FAILED or (days[d]["result"] == UNFINISHED and d != today)]
    waiting = any(day["result"] == WAITING for day in days.values())
    over = today not in days or days[today]["result"] == FAILED
    return {
        "days": days, "attempts": len(counted), "failed": len(failed), "contact_days": len(names), "waiting": waiting, "success": first is not None,
        "needed": len([d for d in counted if d <= first]) if first else None,
        "used_up": first is None and not waiting and (len(failed) >= ATTEMPTS or (len(names) >= CONTACT_DAYS and over)),
        # Once may be a website that was rebuilt; twice is a website that alternates.
        "alternates": sum(days[d]["changed"] for d in failed) >= 2,
    }


def why_not(now: dict, step: str, today: str) -> str | None:
    """What speaks against contacting the site now, or None. step: "look" or "capture"."""
    day = now["days"].get(today)
    if now["waiting"]:
        return "the last capture waits for your answers; please open the sheet. They need no new visit"
    if now["contact_days"] >= CONTACT_DAYS and day is None:
        return f"the site has been contacted on {CONTACT_DAYS} days; no further contact"
    if day and day["result"] == FAILED:
        return "today's attempt has failed; the next attempt must be on another day"
    if step == "look" and day and day["looked"]:
        return "today's look has been made; there is one look per attempt day"
    return None
