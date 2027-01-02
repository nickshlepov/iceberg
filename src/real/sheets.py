"""The look sheet: one page per site on which Nick confirms what a look has found.

    serve(site, folder)    opens the page in Nick's own browser and waits until
                           it is saved; called by "python -m src.real.capture sheet"

The page comes from a small server on this computer only (127.0.0.1, a random
address, gone once the sheet is saved). It loads nothing from outside and has no
script. All text from the website is shown as plain text.

Nothing is chosen in advance: an answer that was not given is an error and not a
"no". Answers given earlier are shown again, each tied to what it was about (a
label, an address, a passage) and not to its place on the page.

build_sheet() turns the answers into the sheet that banner.py and notice.py
check once more before every visit.

After a capture the sheet asks about what only the capture saw. Those answers go to
the captures that exist; no new visit is needed (capture.answer_captures).
"""
import base64
import hashlib
import http.server
import json
import secrets
import threading
import webbrowser
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import parse_qs

from src.baseline.rules import _norm as norm
from src.real.banner import (ACCEPTS, NEITHER, QUESTION, REJECTS, SAVES, SETTINGS, SWITCHES, SheetError, _signature,
                             check_sheet, meaning)
from src.real import attempts
from src.real.capture import _today, answer_captures, read_json, read_looks, what_to_answer, write_json
from src.real.notice import CANNOT_BELONG, MAX_PARTS, NOTICE_LIKE, _key, _plain, check_notice_sheet

MEANINGS = {ACCEPTS: "accepts", REJECTS: "rejects", SETTINGS: "opens the settings (Settings, Manage, Options)",
            NEITHER: "neither (a link to a text, a switch)",
            SAVES: "saves the switches (like “Save my choices”)"}
FAILS = {"yes": "fails in my ordinary browser too", "no": "loads in my ordinary browser"}
OTHER_ROWS = 2  # empty rows for pages the program did not find


def _id(*about) -> str:
    return hashlib.sha256(json.dumps(about).encode()).hexdigest()[:12]


# --- what the sheet asks ---

def questions(points: dict, earlier: dict) -> dict:
    """Everything to be answered: the new points and those answered earlier."""
    look = points["look"]
    boxes = {f"b{i}": {"steps": [], **b} for i, b in enumerate(look["banners"])}
    boxes |= {f"s{i}": s for i, s in enumerate(look["screens"])}
    labels = {norm(c["label"]): c["label"] for b in boxes.values() for c in b["controls"]
              if meaning(c["label"], c.get("aria", "")) == QUESTION}

    links, must_decide = {}, set()
    for notice in points["notices"]:
        for part in notice["parts"]:
            links.setdefault(_key(part["address"]), {"address": part["address"], "label": "", "why": "was read as the notice"})
            for link in part.get("undecided", []):
                links.setdefault(_key(link["address"]), {**link, "why": "may be a further part"})
                must_decide.add(_key(link["address"]))
        for link in notice.get("proposed", []):
            found = links.setdefault(_key(link["address"]), {**link, "why": link["about"]})
            found["label"] = found["label"] or link["label"]
            found["about"] = link["about"]
    before = earlier.get("notice") or {"parts": [], "declined": []}
    for address in [p["address"] for p in before["parts"]] + before["declined"]:
        links.setdefault(_key(address), {"address": address, "label": "", "why": "answered earlier"})

    texts = {}
    for notice in points["notices"]:
        for part in notice["parts"]:
            for t in part["left_over"]:
                texts[_id(_key(part["address"]), t["text"])] = {**t, "address": part["address"], "new": True}
    for part in before["parts"]:
        for kind in ("ignore", "belongs"):
            for text in part.get(kind, []):
                texts.setdefault(_id(_key(part["address"]), _plain(text)),
                                 {"place": "answered earlier", "text": text, "address": part["address"], "new": False})

    domains = earlier.get("domains") or {"own": {}, "outside": []}
    failures = {f["address"]: f"{f['resource_type']}, {f['why']}" for f in points["failures"]}
    for address in [*earlier.get("known_failures", []), *earlier.get("other_failures", [])]:
        failures.setdefault(address, "answered earlier")
    return {"boxes": boxes, "labels": labels, "links": links, "must_decide": must_decide, "texts": texts,
            "domains": sorted({*points["undecided"], *domains["own"], *domains["outside"]}), "failures": failures,
            "opened": look["opened"]}


def version_of(asked: dict) -> str:
    """Of the questions on the page: an answer to an older page is refused."""
    return _id(sorted(map(repr, asked["boxes"].items())), sorted(asked["labels"]), sorted(map(repr, asked["links"])),
               sorted(asked["texts"]), asked["domains"], sorted(asked["failures"]), repr(asked["opened"]))


def earlier_answers(sheet: dict, look: dict) -> dict:
    """The form as it was filled in, without the answers about the banner if the
    banner has changed since, and without a wish for another look that was met."""
    form = dict(sheet.get("form", {}))
    if sheet.get("look") != look["stamp"]:
        form.pop("follow", None)
    if sheet.get("first_screens") != _first_screens(look):
        for name in ("banner", "reject", "reject_first", "accept", "follow"):
            form.pop(name, None)
    return form


def _first_screens(look: dict) -> list:
    return [[list(c) for c in _signature(b["controls"])] for b in look["banners"]]


# --- from the answers to the sheet ---

def build_sheet(site: str, folder: Path, points: dict, asked: dict, form: dict) -> tuple[dict, list[str]]:
    """form: {field name: list of values}. Returns the sheet and what is still
    wrong with it; only a sheet without a problem is confirmed."""
    look, problems = points["look"], []

    def one(name: str) -> str:
        return (form.get(name) or [""])[0].strip()

    banner, follow = _banner(asked, form, one, problems)
    about_banner = list(problems)
    notice = _notice(folder, asked, one, problems)
    own, outside = {}, []
    for d in asked["domains"]:
        answer = one(f"domain.{d}")
        if answer == "own" and one(f"reason.{d}"):
            own[d] = one(f"reason.{d}")
        elif answer == "own":
            problems.append(f"{d}: please give a short reason why it belongs to the municipality")
        elif answer == "outside":
            outside.append(d)
        else:
            problems.append(f"{d}: does this domain belong to the municipality?")
    failures = {a: one(f"failure.{_id(a)}") for a in asked["failures"]}
    if any(answer not in ("yes", "no") for answer in failures.values()):
        problems.append("does each script or frame under 4 fail in your ordinary browser, too?")
    sheet = {
        "site": site, "look": look["stamp"], "home": look["home"], "confirmed_at": None,
        "banner": banner, "notice": notice, "domains": {"own": own, "outside": outside},
        "known_failures": [a for a, answer in failures.items() if answer == "yes"],
        "other_failures": [a for a, answer in failures.items() if answer == "no"],
        "follow": follow, "first_screens": _first_screens(look), "form": form,
    }
    if follow:  # only a wish for another look: the rest can wait, and nothing is confirmed
        if problems != about_banner:
            sheet["notice"] = None
        problems = about_banner
    else:
        for check, part in ((check_sheet, banner), (check_notice_sheet, notice)):
            try:
                if part is not None:
                    check(part)
            except SheetError as e:
                problems.append(str(e))
    problems += _against_captures(points["captures"], sheet)
    return sheet, list(dict.fromkeys(problems))


def _against_captures(captures, sheet) -> list[str]:
    """The clicks of a capture were made by the sheet of its time. Another answer
    about the banner cannot change them afterwards."""
    if sheet["follow"]:
        waits = any(attempts.result_of_capture(r) == attempts.WAITING for _, r in captures)
        return ["the last capture still waits for your answers; please give them first"] if waits else []
    if any(r["sheet"]["banner"] != sheet["banner"] for _, r in captures):
        return ["this sheet has been used for a capture, so the answers about the banner can no longer be changed; "
                "the next attempt day starts with a fresh look and a new sheet"]
    return []


def _banner(asked, form, one, problems) -> tuple[dict | None, list | None]:
    chosen, boxes = one("banner"), asked["boxes"]
    nothing = {"present": False, "controls": [], "answers": {}, "reject": None, "accept": None}
    if chosen == "unseen":
        problems.append("a banner the program cannot find cannot be captured; please tell the engineer")
        return None, None
    if chosen == "none":
        return nothing, None
    if chosen not in boxes:
        problems.append("is there a cookie banner?")
        return None, None

    def control(value: str):
        box, _, number = value.partition(":")
        if box not in boxes or not number.isdecimal() or int(number) >= len(boxes[box]["controls"]):
            return None
        if box != chosen and not box.startswith("s"):
            problems.append("a click was chosen in a box that is not the banner")
            return None
        c = boxes[box]["controls"][int(number)]
        return {k: c[k] for k in ("type", "label", "aria") if k in c}

    answers = {label: one(f"means.{_id(key)}") for key, label in asked["labels"].items() if one(f"means.{_id(key)}")}
    controls = [{k: c[k] for k in ("type", "label", "aria") if k in c} for c in boxes[chosen]["controls"]]
    settings = [c for c in controls if c["type"] not in SWITCHES and meaning(c["label"], c.get("aria", ""), answers) == SETTINGS]
    opened = _opened(asked, one, problems)
    follow = None
    if one("follow") == "yes":
        if not settings:
            problems.append("the next look opens the banner's settings: please mark the control that opens them")
        else:
            follow = settings
    paths = {}
    for action in (REJECTS, ACCEPTS):
        value = one(action)
        last = control(value) if value and value != "none" else None
        if last is None:
            paths[action] = None
            if value != "none" and not follow:
                problems.append(f"which click {action}s?")
            elif not follow:
                _no_way(asked, chosen, answers, action, [c for c in settings if norm(c["label"]) not in opened], problems)
            continue
        box = value.partition(":")[0]
        first = [control(v) for v in form.get("reject_first", []) if v.partition(":")[0] == box] if action == REJECTS else []
        answers |= {c["label"]: NEITHER for c in first if c and c["label"] not in answers}
        paths[action] = boxes[box]["steps"] + [c for c in first if c] + [last]
    return {"present": True, "controls": controls, "answers": answers, **paths, "opened": sorted(opened)}, follow


def _opened(asked, one, problems) -> set[str]:
    """The settings whose screen Nick has really seen. He looks at the picture of
    the whole window, because the program may not find every box."""
    seen = set()
    for o in asked["opened"]:
        answer = one(f"shown.{_id(norm(o['label']))}") if o["picture"] else "no"
        if answer == "yes":
            seen.add(norm(o["label"]))
        elif answer != "no":
            problems.append(f"does the picture show what “{o['label']}” opens?")
    return seen


def _no_way(asked, chosen, answers, action, unseen, problems) -> None:
    """ "There is no way to reject" means: nowhere, also not behind the settings."""
    if unseen:
        problems.append(f"“there is no way to {action}” cannot be confirmed: nobody has seen what “{unseen[0]['label']}” opens. "
                        "Please ask below for the settings to be opened")
    for name, box in asked["boxes"].items():
        for c in box["controls"] if name == chosen or name[0] == "s" else ():
            means = meaning(c["label"], c.get("aria", ""), answers)
            if means == QUESTION:
                problems.append(f"what does “{c['label']}” do? This must be known before “there is no way to {action}”")
            elif means == action or (means == SAVES and action == REJECTS):
                problems.append(f"“there is no way to {action}” is chosen, but “{c['label']}” is marked as one")


def _notice(folder, asked, one, problems) -> dict | None:
    roles, declined = {}, []
    for key, link in asked["links"].items():
        role = one(f"role.{_id(key)}")
        if role == "no":
            declined.append(link["address"])
        elif role:
            roles.setdefault(role, []).append(link["address"])
        elif key in asked["must_decide"]:
            problems.append(f"is this page a part of the notice? {link['label'] or link['address']}")
    for n in range(OTHER_ROWS):
        if one(f"other.{n}") and one(f"other_role.{n}"):
            roles.setdefault(one(f"other_role.{n}"), []).append(one(f"other.{n}"))
        elif one(f"other.{n}") or one(f"other_role.{n}"):
            problems.append("another page needs both its address and its part")

    if one("notice") == "none":
        if roles:
            problems.append("“no privacy page” is chosen, but a page is marked as a part of it")
        for link in asked["links"].values():
            if link.get("about") in NOTICE_LIKE and link["address"] not in declined:
                problems.append(f"no privacy page: then please mark this link as “no part”: {link['label'] or link['address']}")
        return {"present": False, "parts": [], "declined": declined}
    if one("notice") != "yes":
        problems.append("is there a privacy page?")
        return None
    if "1" not in roles:
        problems.append("which page is the main privacy page?")
    parts = []
    for role in sorted(roles):
        if len(roles[role]) > 1:
            problems.append(f"two pages are marked as part {role}")
        address = roles[role][0]
        part = {"address": address, "ignore": [], "belongs": []}
        for name, t in asked["texts"].items():
            if _key(t["address"]) != _key(address):
                continue
            answer = one(f"text.{name}")
            if answer in ("ignore", "belongs"):
                part[answer].append(t["text"])
            elif t["new"]:
                problems.append(f"part {role}: is this text a part of the notice? “{t['text'][:60]}”")
        if one(f"pdf.{role}") == "yes" or address.split("?")[0].lower().endswith(".pdf"):
            part["pdf_text_file"] = f"part-{role}.txt"
            if not (folder / part["pdf_text_file"]).is_file():
                problems.append(f"part {role} is a PDF: please copy its text into the file part-{role}.txt in this site's folder")
        parts.append(part)
    return {"present": True, "parts": parts, "declined": declined, "short": one("short") == "yes"}


def unread_parts(sheet: dict, points: dict) -> int:
    """Confirmed parts that no look and no capture has read yet."""
    read = {_key(p["address"]) for notice in points["notices"] for p in notice["parts"]}
    return sum(_key(p["address"]) not in read and "pdf_text_file" not in p for p in sheet["notice"]["parts"])


# --- the page ---

CSS = """
body { font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1d2329; max-width: 62rem; margin: 2rem auto; padding: 0 1.25rem 4rem; }
h2 { margin-top: 2.5rem; border-bottom: 1px solid #d5dbe0; padding-bottom: .3rem; }
table { border-collapse: collapse; width: 100%; } td, th { text-align: left; vertical-align: top; padding: .45rem .6rem; border-bottom: 1px solid #e3e7ea; }
img { max-width: 100%; border: 1px solid #c9d1d7; } .small { color: #56606a; font-size: .9rem; overflow-wrap: anywhere; }
.problems { background: #fdecea; border-left: 4px solid #b3261e; padding: .5rem 1.25rem; } .notes { background: #fff6df; padding: .5rem 1.25rem; }
.box { background: #f6f8f9; padding: .5rem 1rem; margin: .75rem 0; } .text { white-space: pre-wrap; }
button { font: inherit; padding: .6rem 1.6rem; margin-top: 2rem; } label { display: block; margin: .3rem 0; } td label { margin: 0; }
"""


class Fields:
    """The fields of a form, filled only with what was answered before."""

    def __init__(self, form: dict):
        self.form = form

    def given(self, name: str) -> list[str]:
        return self.form.get(name) or []

    def radio(self, name: str, value: str, words: str) -> str:
        on = " checked" if value in self.given(name) else ""
        return f"<label><input type=radio name='{escape(name)}' value='{escape(value)}'{on}> {words}</label>"

    def tick(self, name: str, value: str, words: str) -> str:
        return self.radio(name, value, words).replace("type=radio", "type=checkbox")

    def select(self, name: str, options: dict, empty: str = "(please choose)") -> str:
        rows = "".join(f"<option value='{escape(v)}'{' selected' if v in self.given(name) else ''}>{escape(w)}</option>"
                       for v, w in {"": empty, **options}.items())
        return f"<select name='{escape(name)}'>{rows}</select>"

    def field(self, name: str, hint: str) -> str:
        return f"<input type=text size=50 name='{escape(name)}' placeholder='{escape(hint)}' value='{escape((self.given(name) or [''])[0])}'>"

    def area(self, name: str, hint: str) -> str:
        return f"<textarea name='{escape(name)}' rows=4 cols=70 placeholder='{escape(hint)}'>{escape((self.given(name) or [''])[0])}</textarea>"


def render(site: str, folder: Path, points: dict, asked: dict, form: dict, problems: list[str]) -> str:
    look = points["look"]

    f = Fields(form)
    radio, tick, select, field = f.radio, f.tick, f.select, f.field

    def picture(name: str | None, words: str) -> str:
        if not name or not (folder / name).is_file():
            return ""
        data = base64.b64encode((folder / name).read_bytes()).decode("ascii")
        return f"<img alt='{escape(words)}' src='data:image/png;base64,{data}'>"

    # 1. the banner
    clicks, banners = {}, []
    for name, box in asked["boxes"].items():
        way = "".join(f"“{s['label']}”, then " for s in box["steps"])
        title = f"Box {int(name[1:]) + 1}" + ("" if box["sure"] else " (perhaps a banner)") if name[0] == "b" \
            else f"Screen after {way.removesuffix(', then ')}"
        rows = ""
        for i, c in enumerate(box["controls"]):
            clicks[f"{name}:{i}"] = f"{way}“{c['label'] or 'no label'}” ({c['type']}, {title.split(' (')[0].lower()})"
            means = meaning(c["label"], c.get("aria", ""))
            answer = {ACCEPTS: "accepts (rubric's list)", REJECTS: "rejects (rubric's list)"}.get(means, "closes only; counts as neither")
            if means == QUESTION:
                answer = select(f"means.{_id(norm(c['label']))}", MEANINGS)
            hidden = f"<div class=small>hidden label: {escape(c['aria'])}</div>" if c.get("aria") else ""
            rows += f"<tr><td>{escape(c['label']) or '(no label)'}{hidden}</td><td>{escape(c['type'])}</td><td>{answer}</td></tr>"
        banners.append(f"<div class=box><h3>{escape(title)}</h3>{picture(box.get('picture'), title)}<p class=text>{escape(box['text'])}</p>"
                       f"<table><tr><th>Label<th>Type<th>What does it do?</tr>{rows}</table></div>")
    choice = "".join(radio("banner", n, f"Yes: {'box ' + str(int(n[1:]) + 1)}") for n in asked["boxes"] if n[0] == "b")
    choice += radio("banner", "none", "No, the picture shows no cookie banner") \
        + radio("banner", "unseen", "Yes, the picture shows one, but it is not in a box below")
    switches = "".join(tick("reject_first", f"{n}:{i}", escape(f"{c['label']} ({'screen' if n[0] == 's' else 'box'} {int(n[1:]) + 1})"))
                       for n, b in asked["boxes"].items() for i, c in enumerate(b["controls"]) if c["type"] in ("checkbox", "radio"))
    for o in asked["opened"]:
        label = escape(o["label"])
        if o["picture"]:
            banners.append(f"<div class=box><h3>The window after a click on “{label}”</h3>{picture(o['picture'], 'The settings')}"
                           "<p>If it shows a way to reject that is in none of the boxes, stop here and tell the engineer.</p>"
                           f"<p>Does this picture show what “{label}” opens? "
                           f"{select('shown.' + _id(norm(o['label'])), {'yes': 'yes', 'no': 'no'})}</p></div>")
        else:
            banners.append(f"<div class=box><h3>“{label}” could not be opened</h3><p>{escape(o['problem'] or '')}</p></div>")
    settings = tick("follow", "yes", "A way to reject or accept may be behind the settings. Save this sheet now without confirming it; "
                                     "the look on the next attempt day then opens every control marked as “opens the settings”.") \
        + "<p class=small>That look also reads the privacy pages, so please fill in part 2 before you save.</p>"
    ways = ""
    if asked["boxes"]:
        ways = f"""<h3>The clicks</h3><p>Reject: {select(REJECTS, {'none': 'there is no way to reject', **clicks})}</p>
            {'<p>Switches to turn off before that:</p>' + switches if switches else ''}
            <p>Accept: {select(ACCEPTS, {'none': 'there is no way to accept', **clicks})}</p>
            {settings}"""

    # 2. the notice
    parts = {"1": "the main privacy page", **{str(n): f"part {n} of the notice" for n in range(2, MAX_PARTS + 1)}}
    rows = "".join(f"<tr><td>{escape(link['label']) or '(no label)'}<div class=small>{escape(link['address'])}</div></td><td>{escape(link['why'])}</td>"
                   f"<td>{select(f'role.{_id(key)}', {**parts, 'no': 'no part of the notice'}, '(please choose)' if key in asked['must_decide'] else '(may stay empty)')}</td></tr>" for key, link in asked["links"].items())
    rows += "".join(f"<tr><td>{field(f'other.{n}', 'https://… (only if a page is missing above)')}</td><td>added by you</td>"
                    f"<td>{select(f'other_role.{n}', parts, '(may stay empty)')}</td></tr>" for n in range(OTHER_ROWS))
    texts = ""
    for name, t in asked["texts"].items():
        options = {"ignore": "not a part of the notice"}
        if t["place"] not in CANNOT_BELONG:
            options = {"belongs": "belongs to the notice", **options}
        texts += f"<tr><td class=text>{escape(t['text'])}<div class=small>{escape(t['address'])}</div></td><td>{escape(t['place'])}</td><td>{select(f'text.{name}', options)}</td></tr>"
    notice = points["notices"][-1]
    read = "\n".join(("\n" if b["kind"] == "heading" else "") + b["text"] for b in notice["blocks"])
    pictures = [p for part in notice["parts"] for p in part.get("pictures", [])]
    pdfs = "".join(tick(f"pdf.{n}", "yes", f"part {n} is a PDF; I copied its text into part-{n}.txt") for n in parts)

    # 3. domains and failures
    domains = "".join(f"<tr><td>{escape(d)}</td><td>{radio(f'domain.{d}', 'own', 'the municipality’s own')}{radio(f'domain.{d}', 'outside', 'somebody else’s')}</td>"
                      f"<td>{field(f'reason.{d}', 'if its own: why?')}</td></tr>" for d in asked["domains"])
    failures = "".join(f"<tr><td class=small>{escape(a)}</td><td>{escape(why)}</td><td>{select(f'failure.{_id(a)}', FAILS)}</td></tr>"
                       for a, why in asked["failures"].items())

    def listed(title: str, kind: str, items: list[str]) -> str:
        return f"<div class={kind}><p><b>{title}</b></p><ul>{''.join(f'<li>{escape(i)}</li>' for i in items)}</ul></div>" if items else ""

    notes = look["notes"] + [f"the privacy text was not read completely: {r}" for r in notice["reasons"]]
    return f"""<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>Look sheet · {escape(site)}</title><style>{CSS}</style></head><body>
<h1>Look sheet · {escape(site)}</h1>
<p class=small>Look of {escape(look['stamp'])}. {escape(look['home'])}</p>
{listed('Not saved yet. Please check:', 'problems', problems)}{listed('Noticed during the look:', 'notes', notes)}
<form method=post><input type=hidden name=version value='{version_of(asked)}'>
<h2>1. The cookie banner</h2>
<p>This is the first screen of the website. Is there a cookie banner on it?</p>
{picture('look-page.png', 'The first screen')}{choice}{''.join(banners)}{ways}
<h2>2. The privacy page</h2>
{radio('notice', 'yes', 'There is a privacy page')}{radio('notice', 'none', 'This website has no privacy page')}
<table><tr><th>Link<th>Why it is listed<th>What is it?</tr>{rows}</table>
<h3>Text the program could not place</h3>
{f'<table><tr><th>Text<th>Where it stands<th>Your answer</tr>{texts}</table>' if texts else '<p>None.</p>'}
<details><summary>The text that was read</summary><p class=text>{escape(read)}</p></details>
{f"<p>Large pictures on the page, whose text cannot be read: {escape('; '.join(pictures))}</p>" if pictures else ''}
<details><summary>Special cases</summary>{tick('short', 'yes', 'The notice really is this short')}{pdfs}</details>
<h2>3. Domains with a similar name</h2>
{f'<table>{domains}</table>' if domains else '<p>None.</p>'}
<h2>4. Scripts and frames that did not load</h2>
{f'<p>Please look at the same page in your ordinary browser (F12, “Network”).</p><table>{failures}</table>' if failures else '<p>None.</p>'}
<button>Save the sheet</button></form></body></html>"""


# --- the server ---

def save(site: str, folder: Path, form: dict) -> tuple[bool, str]:
    """Handle one submitted page. Returns whether it was saved, and the page to
    show (again) or the message for Nick."""
    points, sheet = what_to_answer(folder), read_json(folder / "sheet.json") or {}
    asked = questions(points, sheet)
    if form.pop("version", None) != [version_of(asked)]:
        problems = ["the questions have changed since this page was opened; please answer again"]
        return False, render(site, folder, points, asked, form, problems)
    sheet, problems = build_sheet(site, folder, points, asked, form)
    if problems:
        return False, render(site, folder, points, asked, form, problems)
    if sheet["follow"]:
        write_json(folder / "sheet.json", sheet)
        day = "on another day" if any(x["day"] == _today() for x in read_looks(folder)) else "today"
        return True, f"saved, not confirmed yet; next: a look {day}, which opens the settings"
    sheet["confirmed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_json(folder / "sheet.json", sheet)
    told = answer_captures(site, folder, sheet)
    unread = unread_parts(sheet, points)
    if unread:
        told.append(f"{unread} page(s) of the notice have not been read yet. The next capture reads them; if it finds text "
                    "nobody has decided on, the sheet asks about it afterwards")
    return True, "confirmed; " + ("; ".join(told) or "next: capture")


def serve(site: str, folder: Path, open_page=webbrowser.open) -> str:
    """Show the sheet until it is saved. Returns the message for the terminal."""
    points, sheet = what_to_answer(folder), read_json(folder / "sheet.json") or {}
    first = render(site, folder, points, questions(points, sheet), earlier_answers(sheet, points["look"]), [])
    return serve_page(first, lambda form: save(site, folder, form), open_page)


def serve_page(first: str, handle, open_page) -> str:
    """Show a page with a form until it is answered. handle(form) returns whether
    that was the end, and the next page to show or else the closing message."""
    secret, done, saved_it = "/" + secrets.token_urlsafe(16), [], threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _answer(self, page: str, status: int = 200):
            body = page.encode("utf-8")
            self.send_response(status)
            for name, value in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))),
                                ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"),
                                ("Content-Security-Policy", "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
                                                            "form-action 'self'; frame-ancestors 'none'")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._answer(first) if self.path == secret else self._answer("", 404)

        def do_POST(self):
            if self.path != secret:
                return self._answer("", 404)
            sent = self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8")
            saved, answer = handle(parse_qs(sent))
            self._answer(f"<!DOCTYPE html><meta charset=utf-8><p>{escape(answer)}. You can close this page.</p>" if saved else answer)
            if saved:
                done.append(answer)
                saved_it.set()

    # With threads: a browser also opens connections it does not use, and one of
    # those would block a server that serves one at a time.
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        open_page(f"http://127.0.0.1:{server.server_address[1]}{secret}")
        while not saved_it.wait(0.5):  # in steps, so that Ctrl+C works on every system
            pass
    finally:
        server.shutdown()
        server.server_close()
    return done[0]
