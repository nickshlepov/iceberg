"""The gate sheet: a capture compared with Nick's own visit in an ordinary browser
(plan, question 10).

    python -m src.real.capture gate practice-01
    python -m src.real.capture gate practice-01 --redo "before.har was the wrong file"

Two pages, one after the other, from the same local server as the look sheet:

  1. What Nick saw. He fills it in during his visit, before he knows any result.
     Saving it locks it, together with the fingerprints of his files. Until page 2
     has been opened he can fill it in again with --redo and a reason; the old page
     is kept. Afterwards never: he would know the result.
  2. The result: companies and text in both, only in the capture or only in his
     browser; the capture's cookies to tick off; the two captures compared; and the
     plan's three questions. From the answers follows whether the site passes.

Nothing is chosen in advance, and an open question is an error, never a "no".

His visit lies in the site's folder, in browser/<day>/:
    before.har   reject.har   accept.har         Chrome's network export
    before-cookies.txt  reject-...  accept-...    one cookie name per line, or "none"
    privacy.txt                                   the copied text of the privacy page
    seen.json                                     page 1; seen-1.json, ...: redone, with the reason
    opened.json                                   since when page 2 has been open
    gate.json                                     page 2
An export may hold cookie values and full addresses. Only host names, times and
blocked requests are read from it, and of a cookie only its name; nothing else is
kept or shown.
"""
import hashlib
import json
import re
import unicodedata
import webbrowser
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from src.baseline.rules import _norm as norm
from src.real.capture import NotReady, _refuse_if_closed, _today, read_address, read_json, write_json
from src.real.complete import ACCEPT, ACTIONS, BEFORE, REJECT, TITLES, VISITS
from src.real.differences import (ASK, DIFFERENT, NEVER, NO_PAIR, PROBLEM, SAME, THIS_SITE, company_of, compare, cookie_key, day_of, facts, host_key,
                                  last_two, show)
from src.real.domains import OUTSIDE, SiteDomains
from src.real.sheets import CSS, Fields, _id, serve_page
from src.real.visit import WEB

SHORT = {BEFORE: "before", REJECT: "reject", ACCEPT: "accept"}
TEXT_FILE = "privacy.txt"
OPENED = "opened.json"
LIST_MARK = re.compile(r"^\s*(?:[•◦▪‣·*\-–]|\(?\w{1,3}[.)])\s+")


class FileProblem(Exception):
    """A file of Nick's visit is missing or cannot be used; the message says why."""


# --- Nick's files ---

def read_text(path: Path) -> str:
    """Plain text from any editor; TextEdit on a Mac saves another format at first."""
    if not path.is_file():
        raise FileProblem(f"{path.name} is missing")
    data = path.read_bytes()
    if data.startswith(b"{\\rtf"):
        raise FileProblem(f"{path.name} is not plain text (in TextEdit: Format, Make Plain Text)")
    try:
        text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError:
        raise FileProblem(f"{path.name} cannot be read; please save it as plain text in UTF-8")
    if not text.strip():
        raise FileProblem(f"{path.name} is empty")
    return text


def read_cookie_names(path: Path) -> list[str]:
    """The first column only: a pasted value is dropped here and never kept."""
    names = [re.split(r"[\t=]", line.strip())[0].strip() for line in read_text(path).splitlines()]
    names = list(dict.fromkeys(n for n in names if n))
    if [n.casefold() for n in names] == ["none"]:
        return []
    return names


def read_export(path: Path, domains: SiteDomains) -> dict:
    """Of Chrome's network export: the outside hosts and the time of the first request."""
    if not path.is_file():
        raise FileProblem(f"{path.name} is missing")
    try:
        entries = [(e["request"]["url"], e["startedDateTime"], str((e.get("response") or {}).get("_error") or ""))
                   for e in json.loads(path.read_text(encoding="utf-8-sig"))["log"]["entries"]]
        entries = [(urlsplit(url).hostname or "", datetime.fromisoformat(when), error)
                   for url, when, error in entries if urlsplit(url).scheme in WEB]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise FileProblem(f"{path.name} is not a network export from Chrome")
    if not any(domains.kind(host) != OUTSIDE for host, _, _ in entries):
        raise FileProblem(f"{path.name} holds no request to this website")
    if any("BLOCKED_BY_CLIENT" in error for _, _, error in entries):
        raise FileProblem(f"{path.name}: something in your browser blocked requests, for example an extension; "
                          "please repeat the visit in a fresh profile without extensions")
    return {"hosts": sorted({h for h, _, _ in entries if domains.kind(h) == OUTSIDE}), "began": min(w for _, w, _ in entries)}


def site_domains(folder: Path) -> SiteDomains:
    sheet = read_json(folder / "sheet.json") or {}
    return SiteDomains(sheet.get("home") or read_address(folder), (sheet.get("domains") or {}).get("own"))


def visits_of(form: dict) -> list[str]:
    """The visits Nick could make, by what he saw."""
    return [BEFORE] + [v for v in (REJECT, ACCEPT) if _one(form, "banner") == "yes" and _one(form, ACTIONS[v]) != "none"]


def files_of(form: dict) -> list[str]:
    names = [f"{SHORT[v]}{end}" for v in visits_of(form) for end in (".har", "-cookies.txt")]
    return names + ([TEXT_FILE] if _one(form, "notice") == "yes" else [])


def read_files(folder: Path, own: Path, form: dict) -> tuple[dict, list[str]]:
    """Everything Nick saved, and what is wrong with it."""
    found, problems, domains = {"visits": {}, "text": None}, [], site_domains(folder)

    def attempt(read, *args):
        try:
            return read(*args)
        except FileProblem as e:
            problems.append(str(e))
    for v in visits_of(form):
        found["visits"][v] = {"export": attempt(read_export, own / f"{SHORT[v]}.har", domains),
                              "cookies": attempt(read_cookie_names, own / f"{SHORT[v]}-cookies.txt")}
    if _one(form, "notice") == "yes":
        found["text"] = attempt(read_text, own / TEXT_FILE)
    return found, problems


def fingerprints(own: Path, form: dict) -> dict:
    return {n: hashlib.sha256((own / n).read_bytes()).hexdigest() if (own / n).is_file() else None for n in files_of(form)}


def _one(form: dict, name: str) -> str:
    return (form.get(name) or [""])[0].strip()


def own_folder(folder: Path) -> Path:
    """The day of Nick's visit. One that he has begun comes first, as long as it
    can still be finished: today, or with two captures from its own day."""
    days = sorted(p for p in (folder / "browser").glob("????-??-??") if p.is_dir())
    for day in reversed(days):
        if ((day / "seen.json").is_file() or (day / OPENED).is_file() or redone(day)) and not (day / "gate.json").is_file() and (day.name == _today() or _has_pair(folder, day.name)):
            return day
    today = folder / "browser" / _today()
    if (today / "gate.json").is_file():
        raise NotReady("the gate sheet of today's visit is finished")
    today.mkdir(parents=True, exist_ok=True)
    return today


def _has_pair(folder: Path, day: str) -> bool:
    try:
        return bool(last_two(folder, day))
    except NotReady:
        return False


# --- page 1: what Nick saw ---

WAYS = {"first": "on the first screen", "settings": "only behind the settings", "none": "nowhere"}


def check_seen(form: dict) -> list[str]:
    problems = []

    def ask(name: str, allowed, question: str):
        if _one(form, name) not in allowed:
            problems.append(question)
    ask("banner", ("yes", "no"), "was there a cookie banner?")
    if _one(form, "banner") == "yes":
        if not _lines(form, "controls"):
            problems.append("which buttons and links did the banner have?")
        for visit, action in ACTIONS.items():
            ask(action, WAYS, f"where was the way to {action}?")
            if _one(form, action) in ("first", "settings"):
                ask(f"closed.{action}", ("yes", "no"), f"did the banner close after {action.capitalize()} and stay away?")
    elif _one(form, "banner") == "no" and (_lines(form, "controls") or any(_one(form, a) for a in ACTIONS.values())):
        problems.append("“no banner” is chosen, but something about a banner is filled in")
    ask("notice", ("yes", "no"), "was there a privacy page?")
    ask("odd", ("yes", "no"), "was anything unusual?")
    if _one(form, "odd") == "yes" and not _one(form, "odd_text"):
        problems.append("what was unusual?")
    return problems


def _lines(form: dict, name: str) -> list[str]:
    return [" ".join(line.split()) for line in _one(form, name).splitlines() if line.strip()]


def _listed(title: str, kind: str, items: list[str]) -> str:
    return f"<div class={kind}><p><b>{title}</b></p><ul>{''.join(f'<li>{escape(i)}</li>' for i in items)}</ul></div>" if items else ""


def _page(title: str, body: str) -> str:
    return (f"<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>{escape(title)}</title><style>{CSS}</style></head>"
            f"<body><h1>{escape(title)}</h1>{body}</body></html>")


def render_seen(site: str, own: Path, form: dict, problems: list[str]) -> str:
    f = Fields(form)

    def ways(action: str) -> str:
        return (f"<p>Way to {action}: {f.select(action, WAYS)}</p><p>After {action.capitalize()}: did the banner close, and stay away on "
                f"the next page? {f.select(f'closed.{action}', {'yes': 'yes', 'no': 'no'}, '(only if you could click it)')}</p>")
    steps = [
        "Use a fresh Chrome profile: a guest profile, or the “Gate” profile with all browsing data deleted. Never your usual one: "
        "its cookies, extensions and sign-ins would change what you see.",
        "Press F12, open “Network”, tick “Preserve log”.",
        "Open the website, wait, scroll down once. Answer part 1 below.",
        "Save the network list with the export button as before.har. Write the cookie names (“Application”, “Cookies”, every "
        "address listed there) into before-cookies.txt, one per line; if there are none, write: none",
        "Clear the network list, click Reject, open the privacy page. Save reject.har and reject-cookies.txt.",
        "Delete the browsing data (or open a new guest window), open the website again, clear the list, click Accept, open the privacy page. Save accept.har and accept-cookies.txt.",
        "On the privacy page: select all, copy, and paste into privacy.txt. With several pages: one below the other.",
    ]
    return _page(f"Gate sheet · {site} · 1. What you saw", f"""
{_listed('Not saved yet. Please check:', 'problems', problems)}
<p>Please fill this in during your visit. It shows nothing from the capture. Once the result has been opened, it can no longer be changed.</p>
<ol>{''.join(f'<li>{escape(s)}</li>' for s in steps)}</ol>
<p>A step that the website makes impossible is left out, with its files. All files go into this folder:</p>
<p class=small>{escape(str(own.resolve()))}</p>
<form method=post><input type=hidden name=page value=seen>
<h2>1. The cookie banner</h2>
<p>Was there a cookie banner on the first screen?</p>{f.radio('banner', 'yes', 'yes')}{f.radio('banner', 'no', 'no')}
<p>If yes: every button, link and switch on its first screen, one per line, exactly as written there.</p>{f.area('controls', 'one per line')}
{ways('reject')}{ways('accept')}
<h2>2. The privacy page</h2>
<p>Does the website have a privacy page?</p>{f.radio('notice', 'yes', 'yes')}{f.radio('notice', 'no', 'no')}
<h2>3. Anything unusual?</h2>
<p>For example an error, a “verify you are human” page, or a page that did not finish loading.</p>
{f.radio('odd', 'no', 'no')}{f.radio('odd', 'yes', 'yes, namely:')}{f.area('odd_text', '')}
<p><button>Save and lock</button></p></form>""")


# --- the comparison with the capture ---

def both_and_only(ours: dict, his: dict) -> dict:
    """Two {key: names}; returns the three groups of the sheet, each {key: names}."""
    return {"both": {k: ours[k] | his[k] for k in sorted(ours.keys() & his.keys())},
            "capture": {k: ours[k] for k in sorted(ours.keys() - his.keys())},
            "browser": {k: his[k] for k in sorted(his.keys() - ours.keys())}}


def compare_with_browser(record: dict, form: dict, files: dict) -> dict:
    ours, visits = facts(record), {}
    for name in VISITS:
        mine, his = ours["visits"][name], files["visits"].get(name)
        entry = {"capture": mine["state"], "browser": "made" if his else "not made", "domains": None, "cookies": [], "cookies_browser": []}
        if mine["state"] == "made" and his:
            hosts = {}
            for host in his["export"]["hosts"]:
                hosts.setdefault(host_key(host), set()).add(host)
            entry["domains"] = both_and_only(mine["domains"], hosts)
            # Nick writes down names only, so a name on two domains counts for both.
            listed = {}
            for cookie in his["cookies"]:
                listed.setdefault(cookie_key(cookie), set()).add(cookie)
            entry["cookies"] = [{"id": _id(name, *key), "names": sorted(names), "where": key[1], "listed": key[0] in listed}
                                for key, names in sorted(mine["cookies"].items())]
            have = {key[0] for key in mine["cookies"]}
            entry["cookies_browser"] = sorted(c for key, names in listed.items() if key not in have for c in names)
        visits[name] = entry
    controls = {norm(c["label"]): {c["label"] or "(no label)"} for c in (record["banner"] or {}).get("controls", [])}
    return {
        "banner": {"capture": record["banner"] is not None and record["banner"]["present"], "recorded": record["banner"] is not None,
                   "browser": _one(form, "banner") == "yes"},
        "controls": both_and_only(controls, {norm(c): {c} for c in _lines(form, "controls")}),
        "visits": visits, "text": compare_text(record, files["text"]),
    }


def compare_text(record: dict, copied: str | None) -> dict:
    """Passage by passage in one direction, line by line in the other. What the
    capture saw and set aside (menu, footer, forms) is not missing from it."""
    notice = (record["visits"].get(BEFORE, {}).get("record") or {}).get("notice") or {}
    blocks = [b["text"] for b in notice.get("blocks", [])]
    aside = [p["text"] for part in notice.get("parts", []) for kind in ("skipped", "ignored", "left_over") for p in part.get(kind, [])]
    lines = list(dict.fromkeys(" ".join(line.split()) for line in re.split(r"[\n\t]", copied or "") if re.search(r"\w", line)))
    theirs, ours, other = _squeeze(copied or ""), _squeeze("".join(blocks)), _squeeze("".join(aside))
    groups = {"both": [], "capture": [b for b in blocks if _squeeze(b) not in theirs], "browser": [], "aside": []}
    for line in lines:
        ways = (_squeeze(line), _squeeze(LIST_MARK.sub("", line)))
        place = "both" if any(w in ours for w in ways) else "aside" if any(w in other for w in ways) else "browser"
        groups[place].append(line)
    return {"capture_has_page": bool(blocks), "browser_has_page": copied is not None, **groups}


def _squeeze(text: str) -> str:
    return re.sub(r"\s", "", unicodedata.normalize("NFKC", text)).casefold()


def nearest(records: list[dict], began: datetime) -> int:
    """The capture to compare with: the one closest in time to Nick's visit."""
    return min((0, 1), key=lambda i: abs(datetime.fromisoformat(records[i]["captured_at"]) - began))


def result_of(folder: Path, own: Path, seen: dict) -> dict:
    """Everything page 2 shows. Raises NotReady if there is nothing to show yet."""
    form = seen["form"]
    if fingerprints(own, form) != seen["files"]:
        raise NotReady("your files have changed since you saved what you saw. Please put the old ones back"
                       + ("" if (own / OPENED).is_file() else '; or, if a file was wrong, fill in page 1 again with --redo "reason"'))
    files, problems = read_files(folder, own, form)
    if problems:
        raise NotReady("; ".join(problems))
    paths, records = last_two(folder, own.name)
    pair = compare(*records)
    if pair["result"] == NO_PAIR:
        raise NotReady("the last two captures of that day do not count as a pair: " + "; ".join(pair["why_no_pair"]))
    began = files["visits"][BEFORE]["export"]["began"]
    if day_of(began.isoformat()) != own.name:
        raise NotReady("before.har is from another day than this visit")
    chosen = nearest(records, began)
    minutes = round((began - datetime.fromisoformat(records[chosen]["captured_at"])).total_seconds() / 60)
    return {"captures": [p.stem for p in paths], "compared_with": paths[chosen].stem, "minutes_after_capture": minutes,
            "complete": pair["complete"][chosen], "open": records[chosen]["verdict"]["whole"]["open"],
            "pair": pair, "browser": compare_with_browser(records[chosen], form, files)}


# --- page 2: the result and the three questions ---

TICKS = {"yes": "in my browser too", "no": "not in my browser"}
MISSED = {"no": "No, it missed nothing of that kind.", "yes": "Yes, it missed something:"}
SECOND = {"same": "Yes. Nothing that would change a finding differs; small differences are explained below.",
          "website": "It differs, but the website itself changes: my ordinary browser varies too when I reload. I describe it below.",
          "no": "No."}
MARKED = {"rightly": "It is marked complete, and rightly so.", "wrongly": "It is marked complete, but it is not.",
          "incomplete": "It is marked incomplete."}


def to_tick(result: dict) -> list[dict]:
    """The capture's cookies that are not on Nick's own list."""
    return [c for v in result["browser"]["visits"].values() for c in v["cookies"] if not c["listed"]]


def r1_field(difference: dict) -> str:
    return "r1." + _id(difference["item"], difference["only_in"])


def never_explained(result: dict, form: dict) -> list[str]:
    """Differences between the two captures that no explanation can settle."""
    return [d["item"] for d in result["pair"]["differences"]
            if d["rule"] == NEVER or (d["rule"] == ASK and _one(form, r1_field(d)) != "no")]


def by_explanation(result: dict, form: dict) -> bool:
    """Does "the same picture" rest on Nick's explanation of a difference?"""
    return _one(form, "second") == "same" and bool(result["pair"]["differences"])


def has_differences(result: dict, form: dict) -> bool:
    b = result["browser"]
    groups = [b["controls"], b["text"], *(v["domains"] for v in b["visits"].values() if v["domains"])]
    """Between the capture and his browser; those of the two captures are asked about on their own."""
    return bool(any(g["capture"] or g["browser"] for g in groups)
                or b["banner"]["capture"] != b["banner"]["browser"] or b["text"]["capture_has_page"] != b["text"]["browser_has_page"]
                or any(v["capture"] != v["browser"] or v["cookies_browser"] for v in b["visits"].values())
                or any(_one(form, f"cookie.{c['id']}") == "no" for c in to_tick(result)))


def check_answers(result: dict, form: dict) -> list[str]:
    problems = []
    for name, v in result["browser"]["visits"].items():
        for c in v["cookies"]:
            if not c["listed"] and _one(form, f"cookie.{c['id']}") not in TICKS:
                problems.append(f"{TITLES[name]}: is the cookie {c['names'][0]} in your browser too?")
    missed, second, marked = (_one(form, n) for n in ("missed", "second", "marked"))
    for answer, allowed, question in ((missed, MISSED, "question 1 is open"), (second, SECOND, "question 2 is open"),
                                      (marked, MARKED, "question 3 is open")):
        if answer not in allowed:
            problems.append(question)
    if missed == "yes" and not _one(form, "missed_text"):
        problems.append("question 1: what was missed?")
    if missed == "no" and _one(form, "missed_text"):
        problems.append("question 1: “missed nothing” is chosen, but something is described")
    if missed == "yes" and marked == "rightly":
        problems.append("a capture that missed something important is not rightly marked complete (questions 1 and 3)")
    if marked in MARKED and (marked == "incomplete") == result["complete"]:
        problems.append(f"question 3: the program marked this capture as {'complete' if result['complete'] else 'incomplete'}")
    pair = result["pair"]["result"]
    if second in ("same", "website") and pair == PROBLEM:
        problems.append("question 2: one of the two captures is incomplete, so they cannot give the same picture")
    if second == "website" and pair == SAME:
        problems.append("question 2: the two captures do not differ")
    differences = result["pair"]["differences"]
    if any(d["rule"] == ASK and _one(form, r1_field(d)) not in ("yes", "no") for d in differences):
        problems.append("the two captures: does each changed passage of the privacy text touch purposes, sharing, retention, rights or contact?")
    never = never_explained(result, form)
    if second == "same" and never:
        problems.append(f"question 2: {len(never)} of the differences between the two captures can never pass with an explanation, "
                        f"for example “{never[0][:80]}”")
    if second in ("same", "website") and differences and not _one(form, "second_text"):
        problems.append("question 2: please explain the differences between the two captures; without that they cannot pass")
    if has_differences(result, form) and not _one(form, "explained"):
        problems.append("please explain the differences from your browser in a few words; they are explained, not just counted")
    return problems


def outcome(result: dict, form: dict) -> dict:
    """The plan's rule for one site. All three must be true to pass."""
    if not result["complete"]:
        return {"passes": False, "silent_failure": False, "words": "does not pass: an open failure, the capture is marked incomplete"}
    if _one(form, "missed") != "no":
        return {"passes": False, "silent_failure": True,
                "words": "does not pass: a SILENT FAILURE, something important was missed and the capture is marked complete"}
    if _one(form, "marked") != "rightly":
        return {"passes": False, "silent_failure": False, "words": "does not pass: the capture is marked complete, but wrongly"}
    if _one(form, "second") not in ("same", "website") or (by_explanation(result, form) and never_explained(result, form)):
        return {"passes": False, "silent_failure": False, "words": "does not pass: the second capture did not give the same picture"}
    return {"passes": True, "silent_failure": False, "words": "passes"}


def _groups(groups: dict, company: bool = False) -> str:
    rows = ""
    for group, words in (("browser", "only in your browser"), ("capture", "only in the capture"), ("both", "both")):
        for key, names in groups[group].items():
            who = f"<td>{escape(company_of(key))}</td>" if company else ""
            rows += f"<tr><td>{words}</td><td>{escape(', '.join(sorted(names)))}</td>{who}</tr>"
    head = "<tr><th>Found<th>" + ("Domain<th>Company, if in the tracker table" if company else "Button or link") + "</tr>"
    return f"<table>{head}{rows}</table>" if rows else "<p>None on either side.</p>"


def _passages(title: str, items: list[str], shown: bool = True) -> str:
    body = "".join(f"<li class=text>{escape(i)}</li>" for i in items) or "<li>nothing</li>"
    return f"<details{' open' if shown and items else ''}><summary>{title}: {len(items)}</summary><ul>{body}</ul></details>"


def render_result(site: str, result: dict, form: dict, problems: list[str], version: str) -> str:
    f, b = Fields(form), result["browser"]
    yes_no = {True: "a cookie banner", False: "no cookie banner"}
    captured = yes_no[b["banner"]["capture"]] if b["banner"]["recorded"] else "nothing recorded about a banner"
    visits = ""
    for name, v in b["visits"].items():
        visits += f"<h3>{TITLES[name][0].upper() + TITLES[name][1:]}</h3>"
        if v["domains"] is None:
            visits += f"<p>In the capture: {v['capture']}. In your browser: {v['browser']}. There is nothing to compare.</p>"
            continue
        rows = "".join(
            f"<tr><td>{escape(', '.join(c['names']))}</td><td>{escape(c['where'])}</td>"
            f"<td>{'on your list' if c['listed'] else f.select('cookie.' + c['id'], TICKS)}</td></tr>" for c in v["cookies"])
        only = escape(", ".join(v["cookies_browser"])) or "none"
        visits += (f"<p>Outside companies</p>{_groups(v['domains'], company=True)}<p>Cookies of the capture</p>"
                   + (f"<table><tr><th>Cookie<th>Set for<th>In your browser?</tr>{rows}</table>" if rows else "<p>None.</p>")
                   + f"<p>Cookies only on your list: {only}</p>")
    touched = "".join(f"<tr><td class=text>{escape(d['item'])}</td><td>{('first', 'second')[d['only_in'] - 1]} capture</td>"
                      f"<td>{f.select(r1_field(d), {'yes': 'yes', 'no': 'no'})}</td></tr>" for d in result["pair"]["differences"] if d["rule"] == ASK)
    if touched:
        touched = ("<p>Does the changed text touch purposes, sharing, retention, rights or contact?</p>"
                   f"<table><tr><th>Text<th>Only in the<th>Touches one of them?</tr>{touched}</table>")
    t, when = b["text"], result["minutes_after_capture"]
    has = {True: "a privacy page", False: "no privacy page"}
    return _page(f"Gate sheet · {site} · 2. The result", f"""
{_listed('Not saved yet. Please check:', 'problems', problems)}
<p class=small>Compared with the capture of {escape(result['compared_with'])} (UTC), the nearer one in time. Your visit began
{abs(when)} minutes {'after' if when >= 0 else 'before'} it. The program marked it <b>{'complete' if result['complete'] else 'INCOMPLETE'}</b>.</p>
{_listed('Why it is incomplete:', 'notes', [f"{o['name']}: {o['why']}" for o in result['open']])}
<form method=post><input type=hidden name=page value=result><input type=hidden name=version value='{version}'>
<h2>The cookie banner</h2><p>In the capture: {captured}. In your browser: {yes_no[b['banner']['browser']]}.</p>{_groups(b['controls'])}
<h2>Companies and cookies</h2>
<p>Cookies on your own list count as seen. For each of the others, please look again and answer.</p>{visits}
<h2>The privacy page</h2><p>In the capture: {has[t['capture_has_page']]}. In your browser: {has[t['browser_has_page']]}.</p>
{_passages('Only in your browser', t['browser'])}{_passages('Only in the capture', t['capture'])}
{_passages('In your browser; the capture saw it and set it aside (menu, footer, forms)', t['aside'], False)}{_passages('Both', t['both'], False)}
<h2>The two captures</h2>{show(result['pair'])}{touched}
<h2>Your answers</h2>
<p>How do you explain the differences between the capture and your browser?</p>{f.area('explained', 'not needed if there are none')}
<h3>1. Did the capture miss anything that would change a finding under the rubric?</h3>
{''.join(f.radio('missed', k, w) for k, w in MISSED.items())}{f.area('missed_text', '')}
<h3>2. Does the second capture give the same picture?</h3>{''.join(f.radio('second', k, w) for k, w in SECOND.items())}
<p>How do you explain the differences between the two captures?</p>{f.area('second_text', 'not needed if there are none')}
<h3>3. Is the capture marked complete, and rightly so?</h3>{''.join(f.radio('marked', k, w) for k, w in MARKED.items())}
<p><button>Save the gate sheet</button></p></form>""")


# --- the two pages in order ---

def version_of(result: dict) -> str:
    return _id(repr(result["captures"]), json.dumps(result["browser"], sort_keys=True, default=sorted), json.dumps(result["pair"]))


def save_seen(site: str, folder: Path, own: Path, form: dict) -> tuple[bool, str]:
    if (own / "seen.json").is_file():
        return True, "what you saw is already saved and locked"
    if (own / OPENED).is_file():
        return True, "not saved: the result has been opened, so page 1 cannot be filled in again"
    problems = check_seen(form)
    if not problems:  # only now is it known which files there must be
        problems = read_files(folder, own, form)[1]
    if problems:
        return False, render_seen(site, own, form, problems)
    write_json(own / "seen.json", {"site": site, "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                   "form": form, "files": fingerprints(own, form)})
    try:
        result = result_of(folder, own, read_json(own / "seen.json"))
    except NotReady as e:
        return True, f"what you saw is saved and locked. The result comes later: {e}"
    return False, open_result(site, own, result)


def open_result(site: str, own: Path, result: dict) -> str:
    """Page 2 for the first time, or again. Noted before it is shown."""
    if not (own / OPENED).is_file():
        write_json(own / OPENED, {"opened_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return render_result(site, result, {}, [], version_of(result))


def redo_seen(own: Path, reason: str) -> None:
    """Page 1 once more. The old one is kept, with the reason."""
    if (own / OPENED).is_file():
        raise NotReady("the result has been opened, so page 1 can no longer be redone")
    if not reason.strip():
        raise NotReady('please give the reason: --redo "..."')
    if not (own / "seen.json").is_file():
        raise NotReady("page 1 has not been saved yet, so there is nothing to redo")
    number = len(redone(own)) + 1
    write_json(own / f"seen-{number}.json", {**read_json(own / "seen.json"), "reason": reason.strip(),
                                             "redone_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    (own / "seen.json").unlink()


def redone(own: Path) -> list[Path]:
    return sorted(own.glob("seen-*.json"))


def save_result(site: str, folder: Path, own: Path, form: dict) -> tuple[bool, str]:
    if (own / "gate.json").is_file():
        return True, "the gate sheet is already saved"
    seen = read_json(own / "seen.json")
    if seen is None:
        return True, "page 1 is not saved yet; please start again"
    try:
        result = result_of(folder, own, seen)
    except NotReady as e:
        return True, f"not saved: {e}"
    version = version_of(result)
    if form.pop("version", None) != [version]:
        return False, render_result(site, result, form, ["the result has changed since this page was opened; please look again"], version)
    problems = check_answers(result, form)
    if problems:
        return False, render_result(site, result, form, problems, version)
    end = outcome(result, form)
    plain = json.loads(json.dumps(result, default=sorted))  # sets become lists
    write_json(own / "gate.json", {"site": site, "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                   **end, "by_explanation": end["passes"] and by_explanation(result, form), "answers": form, "result": plain})
    return True, f"saved: the site {end['words']}"


def serve_gate(site: str, folder: Path, open_page=webbrowser.open, redo: str | None = None) -> str:
    _refuse_if_closed(site, folder)
    own = own_folder(folder)
    if redo is not None:
        redo_seen(own, redo)
    seen = read_json(own / "seen.json")
    if seen is None and (own / OPENED).is_file():
        raise NotReady("the result has been opened, but page 1 (seen.json) is gone; it cannot be filled in again")
    if seen is None:
        first = render_seen(site, own, {}, [])
    else:
        result = result_of(folder, own, seen)
        first = open_result(site, own, result)

    def handle(form: dict) -> tuple[bool, str]:
        page = form.pop("page", None)
        return (save_seen if page == ["seen"] else save_result)(site, folder, own, form)
    return serve_page(first, handle, open_page)
