"""Compare two captures of one real website (plan, question 8).

    python -m src.real.capture compare practice-01     the last two captures

Compared: the banner's controls, the cookies and the outside domains of each
visit, and the privacy text. Both captures must be from the same day, at least
one hour apart. The result says whether they are the same by the plan's test:

    same                  nothing differs and both captures are complete
    different             both are complete. Whether the website itself changes is
                          seen only in an ordinary browser, so Nick decides
    capture problem       at least one is incomplete; even "no difference" would
                          prove nothing then
    not a valid pair      not the same day, or less than an hour apart

Small differences may pass with Nick's written explanation on the gate sheet. Each
difference says whether it may ("rule"):
    never    a cookie or domain of a company in the tracker table or the reference
             list; anything about the banner; a visit that only one capture made
    ask      privacy text: Nick says whether it touches an R1 element; if so, never
    may      everything else

Only the evidence that would reach the bundle is compared: before a choice all
requests, after a choice those after the click.

Names that change from visit to visit would make every pair different, so cookies
and domains are compared by a key, and the real names are shown next to it:
    cookies   the pattern of the tracker table ("_ga_*"), else the name with long
              numbers and random-looking parts replaced by "*"
    domains   the registrable domain ("fonts.example.com" -> "example.com"), but a
              host the tracker table lists keeps its own name: analytics.google.com
              and www.google.com are not the same finding
"""
import re
import webbrowser
from datetime import datetime
from difflib import SequenceMatcher
from html import escape
from pathlib import Path

from src.baseline.rules import _norm as norm
from src.baseline.table import load_table
from src.real.capture import NotReady, read_json, write_json
from src.real.attempts import APART
from src.real.complete import BEFORE, TITLES, VISITS, is_complete
from src.real.domains import OUTSIDE, OWN, SiteDomains
from src.scoring.match import shorten_domain

SAME, DIFFERENT, PROBLEM, NO_PAIR = "same", "different", "capture problem", "not a valid pair"
WORDS = {
    SAME: "The two captures are the same by the plan's test.",
    DIFFERENT: "The two captures are not the same, and both are complete. If a difference would "
               "change a finding, it counts as a change of the website only if your ordinary browser varies too when you "
               "reload; otherwise the capture is unstable.",
    PROBLEM: "At least one capture is incomplete, so this does not show that the captures are the same.",
    NO_PAIR: "These two captures do not count as a pair, so this does not show that the captures are the same.",
}
NEVER, ASK, MAY = "never", "ask", "may"
RULES = {NEVER: "no, never", ASK: "only if it touches no R1 element", MAY: "yes"}
THIS_SITE = "this website"

_TABLE = load_table()
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


# --- names without their changing parts ---

def cookie_key(name: str) -> str:
    vendor = _TABLE.vendor_of_cookie(name)
    if vendor:
        if name in vendor.cookies:
            return name
        return next(p for p in vendor.cookies if p.endswith("*") and name.startswith(p[:-1]))
    parts = re.split(r"([._\-:|]+)", _UUID.sub("*", name))
    return "".join(_steady(part, first=i == 0) for i, part in enumerate(parts))


def _steady(part: str, first: bool) -> str:
    if len(part) >= 8 and sum(c.isdigit() for c in part) >= 2 and any(c.isalpha() for c in part):
        return (part[:2] if first else "") + "*"  # of the first part a little stays, or unrelated cookies would meet
    return re.sub(r"\d{4,}", "*", part)


def host_key(host: str) -> str:
    vendor = _TABLE.vendor_of_host(host)
    if vendor:
        return max((p for p in vendor.hosts if host == p or host.endswith("." + p)), key=len)
    return shorten_domain(host)


def company_of(key: str) -> str:
    """Only what the tracker table knows; empty otherwise."""
    vendor = _TABLE.vendor_of_host(key)
    return vendor.name if vendor else ""


def known_companies() -> dict:
    """Of the tracker table and the reference list: cookie names and domains. The
    list for real websites counts as soon as it exists; it contains the present one.
    Entries the list gives to "the website itself" belong to no company."""
    from src.bundle.bundle import load_reference
    from src.real.bundle import REFERENCE_FILE
    reference = read_json(REFERENCE_FILE) or load_reference()
    entries = {k: [e["match"] for e in reference[k] if e["run_by"] != "the website itself"] for k in ("cookies", "domains")}
    return {"cookies": entries["cookies"], "domains": {shorten_domain(h) for h in [*entries["domains"], *(h for v in _TABLE.vendors for h in v.hosts)]}}


def of_known_company(known: dict, host: str, cookie: str | None = None) -> bool:
    """By the company's whole domain: a map from google.com counts like Google
    Analytics on analytics.google.com. That is the strict side."""
    if host != THIS_SITE and shorten_domain(host) in known["domains"]:
        return True
    return cookie is not None and bool(_TABLE.vendor_of_cookie(cookie) or any(
        cookie == p or (p.endswith("*") and cookie.startswith(p[:-1])) for p in known["cookies"]))


# --- what one capture says ---

def facts(record: dict) -> dict:
    domains = SiteDomains(record["sheet"]["home"], record["sheet"]["domains"]["own"])
    banner = record["banner"]
    notice = record["visits"].get(BEFORE, {}).get("record", {}).get("notice") or {"blocks": []}
    return {
        "complete": is_complete(record),
        "banner": None if banner is None else
        [f"{c['type']}: {c['label']}" + (f" (hidden label: {c['aria']})" if c.get("aria") else "") for c in banner.get("controls", [])],
        "visits": {name: _visit(name, record["visits"].get(name), domains) for name in VISITS},
        "text": [b["text"] for b in notice["blocks"]],
    }


def _visit(name: str, entry: dict | None, domains: SiteDomains) -> dict:
    """state: made, not made, or failed (then its lists prove nothing)."""
    empty = {"cookies": {}, "domains": {}}
    if not entry or "not_made" in entry:
        return {"state": "not made" if entry else "failed", **empty}
    seen = entry["record"]
    if name != BEFORE and (seen.get("choice") or {}).get("state") != name:
        return {"state": "failed", **empty}
    found = {"state": "made", **empty, "cookies": {}, "domains": {}}
    for c in seen["cookies"]:
        host = c["domain"].lstrip(".")
        where = THIS_SITE if domains.kind(host) == OWN else shorten_domain(host)
        found["cookies"].setdefault((cookie_key(c["name"]), where), set()).add(c["name"])
    for r in seen["requests"]:
        if r["domain"] == OUTSIDE and (name == BEFORE or r["phase"] == "after_click"):
            found["domains"].setdefault(host_key(r["host"]), set()).add(r["host"])
    return found


# --- two captures ---

def compare(first: dict, second: dict) -> dict:
    """differences: [{"where", "what", "item", "only_in": 1 or 2, "rule"}]"""
    a, b = facts(first), facts(second)
    found, known = [], known_companies()

    def add(where, what, item, only_in, company=False):
        rule = NEVER if company or what in ("banner", "control", "visit") else ASK if what == "passage" else MAY
        found.append({"where": where, "what": what, "item": str(item), "only_in": only_in, "rule": rule})

    def lists(where, what, one, two):
        """In order: a changed order is a difference, too."""
        for op, i1, i2, j1, j2 in SequenceMatcher(None, one, two, autojunk=False).get_opcodes():
            if op != "equal":
                for side, items in ((1, one[i1:i2]), (2, two[j1:j2])):
                    for item in items:
                        add(where, what, item, side)

    if (a["banner"] is None) != (b["banner"] is None):
        add("banner", "banner", "the banner was recorded", 1 if b["banner"] is None else 2)
    lists("banner", "control", [_Loose(c) for c in a["banner"] or []], [_Loose(c) for c in b["banner"] or []])
    for name in VISITS:
        one, two = a["visits"][name], b["visits"][name]
        if one["state"] != two["state"]:
            add(name, "visit", f"the visit: {one['state']}", 1)
            add(name, "visit", f"the visit: {two['state']}", 2)
            continue
        for key in sorted(one["cookies"].keys() ^ two["cookies"].keys()):
            side = 1 if key in one["cookies"] else 2
            names = sorted((one, two)[side - 1]["cookies"][key])
            add(name, "cookie", f"{', '.join(names)} ({key[1]})", side, any(of_known_company(known, key[1], n) for n in names))
        for key in sorted(one["domains"].keys() ^ two["domains"].keys()):
            side = 1 if key in one["domains"] else 2
            hosts = sorted((one, two)[side - 1]["domains"][key])
            add(name, "outside domain", ", ".join(hosts), side, any(of_known_company(known, h) for h in hosts))
    lists("privacy text", "passage", a["text"], b["text"])

    times, complete = [datetime.fromisoformat(r["captured_at"]) for r in (first, second)], [a["complete"], b["complete"]]
    wrong = _timing(*times)
    if first["test"] != second["test"]:
        wrong.append("one of them is a trial capture")
    result = NO_PAIR if wrong else PROBLEM if not all(complete) else DIFFERENT if found else SAME
    return {
        "captured_at": [r["captured_at"] for r in (first, second)], "complete": complete,
        "same": result == SAME, "result": result, "why_no_pair": wrong, "differences": found,
        "notes": _notes(first, second),
    }


class _Loose(str):
    """A control's label, compared like the rubric compares labels."""
    def __eq__(self, other):
        return norm(self) == norm(other)

    def __hash__(self):
        return hash(norm(self))


def _timing(first: datetime, second: datetime) -> list[str]:
    wrong = []
    if first.astimezone().date() != second.astimezone().date():  # the day where the computer is
        wrong.append("they are not from the same day")
    if second - first < APART:
        wrong.append("they are less than one hour apart")
    return wrong


def _notes(first: dict, second: dict) -> list[str]:
    """Not a part of the test, but it may explain a difference."""
    notes = []
    for key, words in (("browser", "another version of Chrome"), ("harness_version", "another version of the program"),
                       ("system", "another operating system")):
        if first.get(key) != second.get(key):
            notes.append(f"the captures were made with {words}")
    answers = [{k: v for k, v in r["sheet"].items() if k in ("banner", "notice", "domains", "home")} for r in (first, second)]
    if answers[0] != answers[1]:
        notes.append("the look sheet was changed between the captures")
    if (first["banner"] or {}).get("text") != (second["banner"] or {}).get("text"):
        notes.append("the text of the banner differs")
    return notes


def last_two(folder: Path, day: str | None = None) -> tuple[list[Path], list[dict]]:
    """The last two captures; of one day only, if a day is given."""
    files = sorted((folder / "captures").glob("*.json"))
    if day:
        files = [f for f in files if day_of(read_json(f)["captured_at"]) == day]
    if len(files) < 2:
        raise NotReady("this needs two captures of the site" + (", both from the day of your visit" if day else ""))
    return files[-2:], [read_json(f) for f in files[-2:]]


def day_of(moment: str) -> str:
    return datetime.fromisoformat(moment).astimezone().date().isoformat()


# --- to read ---

PLACES = {"banner": "Banner", **{n: t[0].upper() + t[1:] for n, t in TITLES.items()}, "privacy text": "Privacy text"}


def show(result: dict) -> str:
    """The comparison as a piece of a page. All names and texts are escaped."""
    rows = "".join(
        f"<tr><td>{PLACES[d['where']]}</td><td>{d['what']}</td><td class=text>{escape(d['item'])}</td>"
        f"<td>{('first', 'second')[d['only_in'] - 1]} capture</td><td>{RULES[d['rule']]}</td></tr>" for d in result["differences"])
    table = f"<table><tr><th>Where<th>What<th>Name or text<th>Only in the<th>May an explanation settle it?</tr>{rows}</table>" if rows else "<p>No differences.</p>"
    complete = ", ".join(f"the {n} is {'complete' if c else 'INCOMPLETE'}" for n, c in zip(("first", "second"), result["complete"]))
    why = f" Reason: {'; '.join(result['why_no_pair'])}." if result["why_no_pair"] else ""
    notes = "".join(f"<p class=small>Note: {escape(n)}.</p>" for n in result["notes"])
    times = " and ".join(datetime.fromisoformat(t).astimezone().strftime("%Y-%m-%d %H:%M") for t in result["captured_at"])
    return (f"<p class=small>Captures of {times}: {complete}.</p><p><b>{escape(result['result'].capitalize())}.</b> "
            f"{escape(WORDS[result['result']])}{escape(why)}</p>{table}{notes}"
            "<p class=small>Changing parts of names, such as the number in _ga_…, are ignored.</p>")


def compare_last_two(folder: Path, open_page=None) -> str:
    """Saves the comparison and opens it. The message names no address and no company."""
    from src.real.sheets import CSS
    files, records = last_two(folder)
    result = compare(*records)
    out = folder / "comparisons" / f"{files[1].stem}.html"
    write_json(out.with_suffix(".json"), {"captures": [f.stem for f in files], **result})
    out.write_text(f"<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>Two captures</title><style>{CSS}</style></head>"
                   f"<body><h1>Two captures · {escape(records[0]['site'])}</h1>{show(result)}</body></html>", encoding="utf-8", newline="\n")
    (open_page or webbrowser.open)(out.resolve().as_uri())
    return f"{result['result']}: {len(result['differences'])} difference(s). {WORDS[result['result']]}"
