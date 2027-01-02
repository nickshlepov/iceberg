"""The privacy notice of a real website: find it, read it, list what is left over.

    propose(visit)              links that may lead to the privacy page (home page)
    read_notice(visit, sheet)   closes the visit's evidence, then reads the notice
    second_page(sheet, ...)     the page to open after Reject and after Accept

Use read_notice only in the visit before a choice, on the settled home page.
The look uses it too, with a sheet that is not complete yet: what it then
reports as undecided or left over is what Nick has to answer.

The sheet is what Nick confirmed for one site:
    {"present": True,
     "parts": [{"address": "https://...",       the main page first; at most five,
                "ignore": ["Was this helpful?"],   left-over text that is no notice
                "belongs": ["..."]},               left-over text that is notice
               {"address": "https://.../x.pdf", "pdf_text_file": "..."}],
     "declined": ["https://..."],               proposed links that are no part
     "short": True}                             only if the notice really is tiny
or  {"present": False, "parts": [], "declined": [...]}   there is no privacy page

Rules everything here serves:
  - Text is never lost silently. Every passage on a page is either notice, or
    plainly the site's frame (listed), or left over. One left-over passage
    without Nick's answer makes the notice incomplete.
  - The result starts as "incomplete", so an error leaves it that way.
"""
import re
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from playwright.sync_api import Error

from src.real.banner import ChoiceFailed, SheetError, _loaded, _signature, find
from src.real.domains import OUTSIDE

PAGE_SCRIPT = Path(__file__).with_name("notice_page.js").read_text(encoding="utf-8")

MAX_PARTS = 5        # Nick's decision (Q5); the main page counts as one
SHORT_LETTERS = 200  # less than this is more likely an empty or error page

READ, NO_PAGE, INCOMPLETE = "read", "no privacy page", "incomplete"
# Reasons that Nick's answers can settle on a capture that exists; see decide().
LEFT, GONE, FURTHER, PDF, NO_TEXT, SHORT, LINKED = (
    "passage(s) of text left over", "passage(s) marked as notice are not on the page", "link(s) that may lead to a further part are undecided",
    "is a PDF; its text has to be copied into a file", "has no text", "the notice has very little text", "no privacy page is confirmed, but there is a link")
UNREAD = "a page that was confirmed later has not been read in this capture"

# What a link may lead to, by its label or address. Only a help in finding:
# Nick decides which page counts (Q7). The first match counts.
ABOUT = [
    ("privacy", re.compile(r"privacy|confidentialit|vie priv[ée]e|personal information|renseignements personnels", re.I)),
    ("access to information", re.compile(
        r"freedom of information|access to information|acc[èe]s [àa] l.information|m?fippa\b|laimpvp|\bfoi\b", re.I)),
    ("cookies", re.compile(r"cookie|t[ée]moins", re.I)),
    ("terms", re.compile(r"terms (of|and)|disclaimer|legal notice|conditions d.utilisation|avis juridique", re.I)),
]
NOTICE_LIKE = ("privacy", "access to information")

# What happens to a passage, by its place on the page (see notice_page.js).
CAPTURED = ("content", "expandable")
SKIPPED = ("banner", "form", "site frame", "hidden outside")      # listed, needs no answer
LINKS_SKIPPED = ("menu", "looks like a menu or footer", "outside")  # skipped if only links or buttons
CANNOT_BELONG = ("frame", "opens on a click", "embedded document", "unreadable box", "missed by the reader")


def check_notice_sheet(sheet: dict) -> None:
    """Refuse a sheet that contradicts itself. More than five parts are no
    contradiction but a fact about the site: read_notice reports them."""
    parts = sheet.get("parts") or []
    if not isinstance(sheet.get("present"), bool):
        raise SheetError("it is not confirmed whether there is a privacy page")
    if not sheet["present"]:
        if parts:
            raise SheetError("'no privacy page' is confirmed, but pages are given")
        return
    if not parts:
        raise SheetError("the address of the privacy page is missing")
    for part in parts:
        if urlsplit(part.get("address") or "").scheme not in ("http", "https"):
            raise SheetError("a part of the notice has no usable address")
        both = {_plain(t) for t in part.get("ignore", [])} & {_plain(t) for t in part.get("belongs", [])}
        if both:
            raise SheetError(f"the same text is marked as notice and as no notice: {both.pop()!r}")
    keys = [_key(p["address"]) for p in parts]
    if len(set(keys)) != len(keys):
        raise SheetError("the same page is given twice as a part of the notice")
    if set(keys) & {_key(a) for a in sheet.get("declined", [])}:
        raise SheetError("the same page is confirmed and declined")


# --- finding ---

def propose(visit) -> list[dict]:
    """Links on the open page that may lead to a privacy page, the likeliest
    first. Hidden links count too: a menu may be closed."""
    return _candidates(visit, _links(visit, _sure_banners(visit)))


def _candidates(visit, links: list[dict]) -> list[dict]:
    found = {}
    order = [name for name, _ in ABOUT]
    for link in links:
        about = _about(link)
        if about:
            found.setdefault(_key(link["address"]), {**link, "about": about, **_target(visit, link["address"])})
    return sorted(found.values(), key=lambda c: (order.index(c["about"]), c["where"] != "footer", not c["visible"]))


def _about(link: dict) -> str | None:
    words = link["label"] + " " + re.sub(r"[-_/+.]", " ", unquote(urlsplit(link["address"]).path))
    return next((name for name, pattern in ABOUT if pattern.search(words)), None)


def _target(visit, address: str) -> dict:
    parts = urlsplit(address)
    return {"domain": visit.domains.kind(parts.hostname or ""), "pdf": parts.path.lower().endswith(".pdf")}


def _links(visit, banners) -> list[dict]:
    """Links of the page and its visible frames. An unreadable frame raises:
    "no privacy page" must never rest on a page that could not be searched."""
    links = []
    for frame in visit.page.frames:
        main = frame == visit.page.main_frame
        if not main and not _frame_shown(frame):
            continue
        try:
            found = frame.evaluate(PAGE_SCRIPT, {"banners": _boxes(banners) if main else []})["links"]
        except Error:
            if frame.is_detached():
                continue
            raise ChoiceFailed("a frame of the page could not be searched for links")
        links += [{**link, "where": link["where"] if main else "frame"} for link in found
                  if urlsplit(link["address"]).scheme in ("http", "https")]
    return links


def _sure_banners(visit):
    return [b for b in find(visit) if b.sure]


def _boxes(banners):
    return [b._box for b in banners if not b.in_frame]


def _frame_shown(frame) -> bool:
    try:
        return frame.frame_element().is_visible()
    except Error:
        return False  # removed in the meantime


# --- reading ---

def read_notice(visit, sheet: dict) -> dict:
    """Read the whole notice. The outcome is also kept in visit.record["notice"]:

        result   "read", "no privacy page" or "incomplete"
        reasons  why it is incomplete; empty otherwise
        parts    one entry per part: address, what was left over, ...
        blocks   the text as one notice, in the confirmed order; each block
                 carries the number of the part it came from
    """
    check_notice_sheet(sheet)
    outcome = {"result": INCOMPLETE, "reasons": ["did not finish"], "parts": [], "blocks": []}
    visit.record["notice"] = outcome
    parts, reasons = sheet.get("parts") or [], []
    declined = {_key(a) for a in sheet.get("declined", [])}
    try:
        if not visit.record["pages"] or not _loaded(visit.record["pages"][-1]):
            raise ChoiceFailed("the home page did not load")  # not the same as "no privacy page"
        banners = _sure_banners(visit)
        links = _links(visit, banners)
        outcome["proposed"] = _candidates(visit, links)
        linked = {_key(link["address"]) for link in links}
        visit.close_evidence()  # from here on, nothing counts as the site's behaviour
        if not sheet["present"]:
            reasons += _linked(outcome["proposed"], declined)
        elif len(parts) > MAX_PARTS:
            reasons.append(f"the notice has {len(parts)} parts, more than {MAX_PARTS}")
        else:
            known = {_key(p["address"]) for p in parts}
            signatures = [_signature(b.controls) for b in banners]
            for number, part in enumerate(parts, 1):
                entry, blocks = _read_part(visit, part, signatures, linked, known, declined)
                outcome["parts"].append({"number": number, **entry})
                outcome["blocks"] += [{**b, "part": number} for b in blocks]
                reasons += [f"part {number}: {r}" for r in entry["reasons"]]
            if not reasons and not sheet.get("short") and _letters(outcome["blocks"]) < SHORT_LETTERS:
                reasons.append(SHORT)
    except ChoiceFailed as e:
        reasons.append(str(e))
    except Error as e:
        reasons.append("browser error: " + e.message.splitlines()[0])
    outcome["reasons"] = reasons
    if not reasons:
        outcome["result"] = READ if sheet["present"] else NO_PAGE
    return outcome


def _read_part(visit, part, signatures, linked, known, declined) -> tuple[dict, list[dict]]:
    address = part["address"]
    entry = {"address": address, "source": "page", "reasons": [], "left_over": []}
    reasons = entry["reasons"]
    if visit.domains.kind(urlsplit(address).hostname or "") == OUTSIDE and _key(address) not in linked:
        reasons.append("is on another domain, and the site does not link to it")
        return entry, []

    if part.get("pdf_text_file"):
        entry["source"] = "copied by hand from a PDF"
        blocks, problem = _copied(part["pdf_text_file"])
        reasons += problem
        return entry, blocks

    page = visit.open(address)
    settled = visit.record["reading"]["settling"][-1]["settled"]
    if _target(visit, address)["pdf"] or _is_pdf(visit):
        reasons.append(PDF)
        return entry, []
    if not _loaded(page):
        reasons.append("did not load")
        return entry, []
    if _key(visit.page.url) != _key(address):
        reasons.append("the website sent the visit to another address")
        return entry, []
    settled = visit.scroll()["settled"] and settled  # text may load only on scrolling
    if not settled:
        reasons.append("did not settle")

    found = read_page(visit, signatures, part, known)
    entry.update({k: v for k, v in found.items() if k not in ("blocks", "links")})
    linked |= {_key(link["address"]) for link in found["links"]} | {_key(f.url) for f in visit.page.frames}
    entry["undecided"], entry["other_links"] = _further(visit, found["links"], address, known | declined)
    if found["left_over"]:
        reasons.append(f"{len(found['left_over'])} {LEFT}")
    if found["not_found"]:
        reasons.append(f"{len(found['not_found'])} {GONE}")
    if entry["undecided"]:
        reasons.append(f"{len(entry['undecided'])} {FURTHER}")
    if not found["blocks"]:
        reasons.append(NO_TEXT)
    return entry, found["blocks"]


def _copied(file: str) -> tuple[list[dict], list[str]]:
    """The text of a PDF that Nick has copied, and what is wrong with the file."""
    try:
        text = Path(file).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        return [], [f"the file with the copied text could not be read ({type(e).__name__})"]
    blocks = [{"kind": "paragraph", "level": None, "text": _plain(t)} for t in re.split(r"\n\s*\n", text) if t.strip()]
    return blocks, [] if blocks else ["the file with the copied text is empty"]


def _linked(proposed: list[dict], declined: set) -> list[str]:
    return [f"{LINKED} {c['label']!r}" for c in proposed if c["about"] in NOTICE_LIKE and _key(c["address"]) not in declined]


def read_page(visit, signatures: list, part: dict, known: set = frozenset()) -> dict:
    """Read the open page. signatures: the banners seen on the home page; only
    a box offering the same controls is taken for the banner here, so that a
    section about cookies cannot be mistaken for one and dropped."""
    banners = [b for b in _sure_banners(visit) if _signature(b.controls) in signatures]
    found = visit.page.evaluate(PAGE_SCRIPT, {"banners": _boxes(banners)})
    passages = found["passages"] + _missed(found) + _frame_texts(visit, banners, known)
    ignore, belongs = ({_plain(t) for t in part.get(k, [])} for k in ("ignore", "belongs"))
    page = {"root": found["root"], "blocks": [], "left_over": [], "left_over_at": [], "ignored": [], "skipped": [],
            "pictures": found["pictures"], "links": found["links"]}
    for p in passages:
        place, text = p["place"], p["text"]
        block = {"kind": p["kind"], "level": p["level"], "text": text}
        if place in CAPTURED or (text in belongs and place not in CANNOT_BELONG):
            page["blocks"].append(block)
        elif place in SKIPPED or (place in LINKS_SKIPPED and p["controls_only"]):
            page["skipped"].append({"place": place, "text": text})
        elif text in ignore:
            page["ignored"].append({"place": place, "text": text})
        else:
            page["left_over"].append({"place": place, "text": text})
            # Where it stands, so that an answer given later can still put it in its place.
            page["left_over_at"].append({"at": len(page["blocks"]), "kind": p["kind"], "level": p["level"]})
    page["not_found"] = sorted(belongs - {b["text"] for b in page["blocks"]})
    return page


# --- answers given after the capture ---

def decide(notice: dict, sheet: dict) -> dict:
    """The notice of an existing capture with Nick's later answers. Nothing is
    opened: what was left over is now notice or not, a further link is declined, a
    PDF's text has been copied. Returns a new outcome; the old one is not changed."""
    parts, declined = sheet.get("parts") or [], {_key(a) for a in sheet.get("declined", [])}
    new = {**notice, "parts": [], "blocks": []}
    # Reasons about the whole notice. What was read stays read, so an error stays, too.
    reasons = [r for r in notice["reasons"] if not r.startswith(("part ", SHORT, LINKED, UNREAD)) and "parts, more than" not in r]
    read = {_key(p["address"]): p for p in notice["parts"]}
    if not sheet["present"]:
        reasons += _linked(notice.get("proposed", []), declined)
    if len(parts) > MAX_PARTS:
        reasons.append(f"the notice has {len(parts)} parts, more than {MAX_PARTS}")
    for number, part in enumerate(parts, 1):
        entry = read.get(_key(part["address"]))
        if entry is None:
            reasons.append(UNREAD)
            continue
        entry, blocks = _decide_part(entry, [b for b in notice["blocks"] if b["part"] == entry["number"]], part, declined | {_key(p["address"]) for p in parts})
        new["parts"].append({**entry, "number": number})
        new["blocks"] += [{**b, "part": number} for b in blocks]
        reasons += [f"part {number}: {r}" for r in entry["reasons"]]
    if parts and not reasons and not sheet.get("short") and _letters(new["blocks"]) < SHORT_LETTERS:
        reasons.append(SHORT)
    return {**new, "reasons": reasons, "result": INCOMPLETE if reasons else READ if sheet["present"] else NO_PAGE}


def _decide_part(entry: dict, blocks: list[dict], part: dict, answered: set) -> tuple[dict, list[dict]]:
    settled = (LEFT, GONE, FURTHER, NO_TEXT, *((PDF,) if part.get("pdf_text_file") else ()))
    entry = {**entry, "reasons": [r for r in entry["reasons"] if not r.endswith(settled)]}
    if part.get("pdf_text_file"):
        blocks, problem = _copied(part["pdf_text_file"])
        entry.update(source="copied by hand from a PDF", reasons=entry["reasons"] + problem)
        return entry, blocks
    ignore, belongs = ({_plain(t) for t in part.get(k, [])} for k in ("ignore", "belongs"))
    left, at, ignored, taken, whole = [], [], list(entry.get("ignored", [])), {}, []
    for p, where in zip(entry["left_over"], entry.get("left_over_at", [])):
        if p["text"] in belongs and p["place"] not in CANNOT_BELONG:
            taken.setdefault(where["at"], []).append({"kind": where["kind"], "level": where["level"], "text": p["text"]})
        elif p["text"] in ignore:
            ignored.append(p)
        else:
            left.append(p)
            at.append(where)
    places = [0] * (len(blocks) + 1)  # how far a passage that is still open moves down
    for i in range(len(blocks) + 1):
        places[i] = len(whole)
        whole += taken.get(i, []) + blocks[i:i + 1]
    at = [{**w, "at": places[w["at"]] + len(taken.get(w["at"], []))} for w in at]
    gone = sorted(belongs - {b["text"] for b in whole}) if "not_found" in entry else []
    undecided = [u for u in entry.get("undecided", []) if _key(u["address"]) not in answered]
    entry.update(left_over=left, left_over_at=at, ignored=ignored, undecided=undecided, not_found=gone)
    entry["reasons"] += [f"{len(x)} {words}" for x, words in ((left, LEFT), (gone, GONE), (undecided, FURTHER)) if x]
    if not whole and not entry["reasons"]:
        entry["reasons"].append(NO_TEXT)
    return entry, whole


def answerable(notice: dict) -> bool:
    """Could answers alone make this notice complete? Not if a page did not load or
    is empty; but a page whose whole text was left over has "no text" as well."""
    other = [r for r in notice["reasons"] if not r.endswith(NO_TEXT)]
    return all(r.endswith((LEFT, GONE, FURTHER, PDF, SHORT)) or r.startswith(LINKED) for r in other) and bool(other or not notice["reasons"])


def open_points(notice: dict, answered: bool) -> bool:
    """Is there a question about the notice without an answer? That the text is
    short is a tick on the sheet: once the sheet was saved again, it is answered."""
    asked = (LEFT, FURTHER, PDF) + (() if answered else (SHORT, GONE))
    return any(r.endswith(asked) or r.startswith(LINKED) for r in notice["reasons"])


def _missed(found: dict) -> list[dict]:
    """A check by another way: each line of the browser's own text of the
    content area must be somewhere among the passages."""
    have = _squeeze("".join(p["text"] for p in found["passages"]))
    lines = re.split(r"[\n\t]", found["browser_text"])
    return [_extra("missed by the reader", line) for line in lines
            if re.search(r"\w", line) and _squeeze(line) not in have]


def _frame_texts(visit, banners, known: set) -> list[dict]:
    """Text in frames is not read as notice, but never dropped silently. If the
    notice stands in a frame, Nick can confirm the frame's address as a part."""
    texts, banner_frames = [], [b._box.owner_frame() for b in banners if b.in_frame]
    for frame in visit.page.frames:
        if frame == visit.page.main_frame or frame in banner_frames or _key(frame.url) in known:
            continue
        top = frame
        while top.parent_frame != visit.page.main_frame:
            top = top.parent_frame
        try:
            shown = _frame_shown(frame) and _frame_shown(top)
            if not shown or top.frame_element().evaluate("el => Boolean(el.closest('body > header, body > footer, nav'))"):
                continue
            text = frame.evaluate("document.body ? document.body.innerText : ''")
        except Error:
            if frame.is_detached():
                continue
            text = f"(a frame from {urlsplit(frame.url).hostname} that could not be read)"
        if re.search(r"\w", text):
            texts.append(_extra("frame", text))
    return texts


def _further(visit, links: list[dict], address: str, answered: set) -> tuple[list[dict], list[dict]]:
    """Links that may lead to a further part of the notice: on the site itself,
    below this page's address, or in the text with a word about privacy. The
    second list (other domains, related topics) is only information."""
    here, path = _key(address), urlsplit(address).path.rstrip("/")
    undecided, other = {}, {}
    for link in links:
        key, parts = _key(link["address"]), urlsplit(link["address"])
        if key == here or key in answered or parts.scheme not in ("http", "https"):
            continue
        target, about = _target(visit, link["address"]), _about(link)
        same_host = key[0] == here[0]
        below = bool(path) and same_host and parts.path.startswith(path + "/")
        in_text = link["where"] == "content"
        if target["domain"] != OUTSIDE and (below or (in_text and about == "privacy")):
            undecided.setdefault(key, {**link, **target})
        elif in_text and about:
            other.setdefault(key, {**link, **target, "about": about})
    return list(undecided.values()), list(other.values())


def second_page(sheet: dict, home_url: str, domains) -> str:
    """The page to open after Reject and after Accept: the main privacy page,
    never a further part. The home page again, if the notice is a PDF, on
    another domain or missing."""
    if not sheet["present"]:
        return home_url
    main = sheet["parts"][0]
    parts = urlsplit(main["address"])
    if main.get("pdf_text_file") or parts.path.lower().endswith(".pdf") or domains.kind(parts.hostname or "") == OUTSIDE:
        return home_url
    return main["address"]


# --- small helpers ---

def _is_pdf(visit) -> bool:
    try:
        return visit.page.evaluate(
            "document.contentType === 'application/pdf' || Boolean(document.querySelector(\"embed[type='application/pdf']\"))"
            " && document.body.children.length === 1")
    except Error:
        return False


def _extra(place: str, text: str) -> dict:
    return {"kind": "paragraph", "level": None, "text": _plain(text), "place": place, "controls_only": False}


def _plain(text: str) -> str:
    return " ".join(text.split())


def _squeeze(text: str) -> str:
    return re.sub(r"\s", "", text).casefold()


def _letters(blocks: list[dict]) -> int:
    return sum(c.isalpha() for b in blocks for c in b["text"])


def _key(address: str) -> tuple:
    """Two addresses with the same key are the same page: http or https, "www."
    and a last "/" make no difference, nor does a jump mark within the page."""
    parts = urlsplit(address)
    host = (parts.hostname or "").removeprefix("www.")
    route = parts.fragment if parts.fragment.startswith(("/", "!")) else ""
    return host, parts.port if parts.port not in (80, 443) else None, unquote(parts.path).rstrip("/"), \
        tuple(sorted(parse_qsl(parts.query, keep_blank_values=True))), route
