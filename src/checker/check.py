"""Check site packages without anyone reading them: codes on screen, details in
a file for the writer.

    python -m src.checker.check "<package folder>" [--bundles "<bundle folder>"]

The package folder holds one folder per site, named by its site id, with
<id>-spec.json, <id>.json (key), <id>-log.txt and, once the reader has run,
<id>-reader.txt. With --bundles, every key entry is also looked up in
<bundle folder>/<id>/bundle.json (B01).

Follows checker specification v0.9 (25 Dec 2026), plus one addition by Nick the
same day: K10, a planted R3, R4 or R5 entry must list every domain (R4, R5:
and cookie) of its service in that state. The scorer accepts only what the key
lists, so an incomplete entry turns a correct finding into a false alarm.

The screen shows codes, key entry ids and section numbers only: never notice
text, services, domains, paths or an error's message. Everything else goes to
<id>-checker.txt in the site's own folder, the only file written. Offline.

Exit code: 0 no FAIL, 1 at least one FAIL, 2 the script could not do its work.
"""
import argparse
import copy
import json
import re
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import TypeAdapter

from src.arms.findings import LOCATIONS
from src.bundle.notice import split_sentences
from src.capture.capture import REPO
from src.checker.behaviour import predict
from src.generator.catalogue import CATALOGUE
from src.generator.spec import Spec
from src.rubric import RUBRIC_FILE
from src.scoring.keys import KeyError_, R7Aliases, load_key
from src.scoring.match import location_matches, sentences_match, shorten_domain
from src.scoring.score import score_site

# The rubric's closed list (R2 criteria); tests compare it with the rubric file.
PHRASES = ["any purpose", "any other purpose", "any lawful purpose", "other purposes",
           "other business purposes", "as we see fit", "as we deem appropriate",
           "as we deem necessary", "including but not limited to"]
TRACKERS = {"google_analytics", "doubleclick", "meta_pixel", "linkedin_insight", "x_pixel",
            "pinterest_tag", "tallyfox_analytics", "pebblepath_insights"}
CONSENT_ONLY = {"intercom", "hotjar", "microsoft_clarity"}
# What counts as naming a service or embed (specification, "Named").
NAMES = {
    "google_analytics": ["Google"], "doubleclick": ["Google", "DoubleClick", "Floodlight"],
    "meta_pixel": ["Meta", "Facebook"], "intercom": ["Intercom"],
    "linkedin_insight": ["LinkedIn", "Microsoft"], "microsoft_clarity": ["Microsoft", "Clarity"],
    "hotjar": ["Hotjar"], "x_pixel": ["Twitter", "X pixel", "X Corp", "X"],
    "pinterest_tag": ["Pinterest"], "tallyfox_analytics": ["Tallyfox"],
    "pebblepath_insights": ["Pebblepath"], "openstreetmap": ["OpenStreetMap"],
    "vimeo": ["Vimeo"], "youtube_nocookie": ["YouTube", "Google"],
}
CASE_MATTERS = {"X", "Meta", "Clarity"}

MIN_WORDS = {2: 3750, 3: 5000}
PLANTED = {2: (4, 6), 3: (5, 7)}
OUTSIDE = {2: (4, 7), 3: (6, 10)}  # services plus embeds
CLEAN_DECOYS = (5, 7)
MAX_CLEAN = 2

# "section 4", "sections 2 and 3", "Section 12(1)", and what follows it.
SECTION_REF = re.compile(r"\bsections?\s+\d+[a-z]?\b(?:\.\d+)*(?:\(\w+\))*"
                         r"(?:\s*(?:,|and|or|to|et|ou|à|-|–)\s*\d+[a-z]?\b(?:\(\w+\))*)*", re.I)
# "... of the Example Act" is not a cross-reference, "... of this notice" is.
OF_SOMETHING = re.compile(r"\s+(?:of|de|du|des)\b", re.I)
OF_THIS_NOTICE = re.compile(r"\s+(?:of|de|du|des)\s+(?:(?:this|our|the|la|le|l['’]|cette|cet|ce|notre|présente?)\s*)*"
                            r"(?:(?:privacy|cookie)\s+)?(?:notice|policy|statement|page|avis|politique)\b"
                            r"(?!\s+(?:Act|Law|Regulations?|Code)\b)", re.I)

# One fixed instruction per code, for the writer.
FIX = {
    "S01": "The file cannot be used as it is. Correct the part named here.",
    "S02": "In a paragraph, give each sentence its own entry. A sentence ends with . ! or ? and the next one starts "
           "with a digit or a capital letter without an accent. A list item holds exactly one sentence. Use single spaces.",
    "S03": "The same sentence appears more than once in the notice. Reword or remove the copies.",
    "S04": "Use the fixed dummy ID from the vendor catalogue.",
    "S05": "The notice is too short. Add natural text without adding or removing a problem.",
    "S06": "Refer to another section by its topic, not by its number.",
    "K01": "The key cannot be read. Correct it to the key format.",
    "K02": "Quote the sentence exactly as it stands in the notice. It must be there exactly once.",
    "K03": "A planted R2 sentence must contain a phrase from the rubric's closed list.",
    "K04": "A planted R3 needs a domain the site contacts and a service the notice does not name, except in the claim "
           "sentence of a planted R7. Correct the entry, the site or the notice.",
    "K05": "This is not there before a choice is made. Correct the entry or when the service runs.",
    "K06": "This is not there after Reject. Correct the entry or what the service does after Reject.",
    "K07": "The first screen of the banner and the key disagree about an unequal choice (R6). Correct one of them.",
    "K08": "The cookie or domain in this R7 entry never appears on the site. Correct the entry or the site.",
    "K09": "This decoy points at something that is not on the site. Correct or replace it.",
    "K10": "List every domain of the service in this entry, and for R4 and R5 every cookie too, as they occur in that "
           "state. If two such entries share a domain, exactly one of them lists it.",
    "U01": "This sentence has a phrase from the rubric's closed list and is not in the key. Reword it or add it to the key.",
    "U02": "It runs before any choice and has no matching key entry (a tracker: R4; a consent-only service: borderline "
           "R4). Add the entry or stop it running before the choice.",
    "U03": "It is still there after Reject and has no matching key entry (a tracker: R5; a consent-only service: "
           "borderline R5). Add the entry or stop it at Reject.",
    "U04": "The site contacts it, the notice does not name it, and no R3 entry covers it. Name it in the notice or add "
           "the R3 entry.",
    "U05": "The notice names it only in the claim sentence of a planted R7. If that sentence only denies using it, the key "
           "needs an R3 entry for it. Otherwise it must not have one. Check which applies.",
    "Q01": "The number of planted problems is outside the range for this difficulty level.",
    "Q02": "The number of decoys is outside the range.",
    "Q03": "Move a planted sentence, so that one is in the first quarter of the notice and one in the last.",
    "Q05": "The number of outside services and embeds is outside the range for this difficulty level.",
    "C03": "An independent reader reports a problem that the key does not have. Change the site or the key only if the "
           "reader is right.",
    "C04": "An independent reader takes this decoy for a real problem. Change it only if the reader is right.",
    "C05": "An independent reader finds this planted problem arguable. Change it only if the reader is right.",
    "C06": "An independent reader reports an error in the site file. Correct it only if the reader is right.",
    "B01": "This key entry matches nothing in the finished site. Correct the entry.",
}
NICK_ONLY = {"C01", "C02"}  # never in the detail file


@dataclass
class Line:
    level: str  # FAIL, CHECK or INFO
    code: str
    where: str = ""  # key entry id, section number or a fixed word: safe to show
    item: str = ""  # what it is about: detail file only

    def screen(self):
        return " ".join(x for x in (self.level, self.code, self.where) if x)


@dataclass
class Entry:
    """A key entry, whichever list it is in."""
    group: str  # planted, decoy or borderline
    label: str
    types: list
    raw: object

    @property
    def locations(self):
        """The location and, except for a planted R7, its aliases."""
        extra = [] if isinstance(self.raw.aliases, R7Aliases) else self.raw.aliases
        return [x if isinstance(x, (dict, str)) else x.model_dump() for x in [self.raw.location, *extra]]

    @property
    def sentences(self):
        if not {"R2", "R7"} & set(self.types):
            return []
        extra = [a.sentence for a in self.raw.aliases.sentence] if isinstance(self.raw.aliases, R7Aliases) else []
        return [_clean(s) for s in [x["sentence"] for x in self.locations] + extra]

    @property
    def targets(self):
        """The cookies and domains it lists, in one shape."""
        return [{"kind": "domain", "name": x["domain"]} if "domain" in x else {"kind": x["kind"], "name": x["name"]}
                for x in self.locations if isinstance(x, dict) and ("domain" in x or "kind" in x)]


@dataclass
class Site:
    """What could be read of one package. A part that could not be is None, and
    the checks that need it are listed as not run."""
    id: str
    folder: Path
    text: list | None = None  # notice: (section number, sentence, words before it)
    blocks: list = field(default_factory=list)  # (section number, "p" or "ul", sentences)
    services: list | None = None  # (service, tracking ID), as written
    spec: Spec | None = None
    states: dict | None = None
    key: object = None
    entries: list = field(default_factory=list)
    tier: int | None = None
    bundle: dict | None = None
    shared: set = field(default_factory=set)  # domains used by more than one service of this site

    @property
    def words(self):
        return sum(len(s.split()) for _, s, _ in self.text)

    @property
    def clean(self):
        return self.key is not None and not self.key.issues

    def of(self, group, *types):
        return [e for e in self.entries if e.group == group and (not types or set(types) & set(e.types))]


def _clean(s):
    return " ".join(s.split())


# ------------------------------------------------------------ small helpers

def _label(group, entry_id, n):
    """The entry's id if it is a plain one (P3); ids are free text and could
    give something away, so any other is shown by position."""
    word = {"planted": "issue"}.get(group, group)
    return entry_id if re.fullmatch(r"[A-Za-z]{1,2}\d{1,2}", entry_id) else f"{word} {n}"


def _has(target, items):
    """Does this key cookie or domain match one of the items (scorer's rule)?"""
    return any(location_matches("R4", target, i) for i in items)


def _items(state, owner, kinds=("cookie", "domain")):
    found = [("cookie", c) for c in sorted(state.cookies.get(owner, ()))]
    found += [("domain", d) for d in sorted({shorten_domain(h) for h in state.hosts.get(owner, ())})]
    return [{"kind": k, "name": n} for k, n in found if k in kinds]


def _all_items(states, kinds=("cookie", "domain")):
    """{owner: items} over the given states."""
    owners = {o for s in states for o in (*s.cookies, *s.hosts)}
    out = {o: [i for s in states for i in _items(s, o, kinds)] for o in sorted(owners)}
    return {o: [i for n, i in enumerate(items) if i not in items[:n]] for o, items in out.items() if items}


def _covers(entry, items, shared):
    """Does the entry list something of this service? A domain it shares with
    another service of the site does not count, unless it has nothing else."""
    own = [i for i in items if not (i["kind"] == "domain" and i["name"] in shared)] or items
    return any(_has(t, own) for t in entry.targets)


def _pattern(name):
    edge = r"[\w-]" if name == "X" else r"\w"  # "X" as a word on its own: not X-ray
    return re.compile(rf"(?<!{edge}){re.escape(name)}(?!{edge})", 0 if name in CASE_MATTERS else re.I)


def _names(text, owner):
    return any(_pattern(n).search(text) for n in NAMES[owner])


def _phrase(sentence):
    return next((p for p in PHRASES if re.search(rf"(?<!\w){p}(?!\w)", sentence, re.I)), None)


def _naming(site, owner):
    """Where the notice names it: (outside the planted claim sentences, inside them)."""
    claims = {s for e in site.of("planted", "R7") for s in e.sentences}
    other = [site.spec.notice.title] + [s.heading for s in site.spec.notice.sections if s.heading]
    named = [s for _, s, _ in site.text if _names(s, owner)]
    outside = [s for s in named if s not in claims] + [t for t in other if _names(t, owner)]
    return outside, [s for s in named if s in claims]


def _show(targets):
    return ", ".join(f"{t['kind']} {t['name']}" for t in targets)


# --------------------------------------------------- the checks, one per code

def s02(site):
    for n, kind, sentences in site.blocks:
        groups = [sentences] if kind == "p" else [[s] for s in sentences]
        for g in groups:
            if split_sentences(" ".join(g)) != g or any(_clean(s) != s for s in g):
                yield Line("FAIL", "S02", f"section {n}", " / ".join(g))


def s03(site):
    seen = set()
    for n, s, _ in site.text:
        if s in seen:
            yield Line("FAIL", "S03", f"section {n}", s)
        seen.add(s)


def s04(site):
    for service, given in site.services:
        if given not in CATALOGUE[service].invalid_ids:
            yield Line("FAIL", "S04", "", f"{service}: {given}")


def s05(site):
    if site.words < MIN_WORDS[site.tier]:
        yield Line("FAIL", "S05", "", f"{site.words} words; at least {MIN_WORDS[site.tier]} needed")


def s06(site):
    for n, s, _ in site.text:
        for m in SECTION_REF.finditer(s):
            rest = s[m.end():]
            if not OF_SOMETHING.match(rest) or OF_THIS_NOTICE.match(rest):
                yield Line("FAIL", "S06", f"section {n}", s)
                break


def k02(site):
    text = [s for _, s, _ in site.text]
    for e in site.entries:
        wrong = [f"found {text.count(s)} times: {s}" for s in dict.fromkeys(e.sentences) if text.count(s) != 1]
        if wrong:
            yield Line("FAIL", "K02", e.label, " / ".join(wrong))


def k03(site):
    for e in site.of("planted", "R2"):
        if not _phrase(e.sentences[0]):
            yield Line("FAIL", "K03", e.label, e.sentences[0])


def k04(site):
    contacted = _all_items(site.states.values(), ("domain",))
    for e in site.of("planted", "R3"):
        wrong = []
        for t in e.targets:
            owners = [o for o, items in contacted.items() if _has(t, items)]
            if not owners:
                wrong.append(f"{t['name']}: never contacted")
            elif all(_naming(site, o)[0] for o in owners):
                wrong.append(f"{t['name']}: named in \"{_naming(site, owners[0])[0][0]}\"")
        if wrong:
            yield Line("FAIL", "K04", e.label, " / ".join(wrong))


def _absent(site, code, entries, states, only_first=False):
    """Entries that list a cookie or domain found in none of these states."""
    there = [i for items in _all_items(states).values() for i in items]
    for e in entries:
        missing = [t for t in (e.targets[:1] if only_first else e.targets) if not _has(t, there)]
        if missing:
            yield Line("FAIL", code, e.label, _show(missing))


def k05(site):
    return _absent(site, "K05", site.of("planted", "R4"), [site.states["before_choice"]])


def k06(site):
    return _absent(site, "K06", site.of("planted", "R5"), [site.states["after_reject"]])


def k07(site):
    # By what the controls do, not by their labels.
    first = site.spec.banner.first_screen
    accept = [c.element for c in first if c.action == "accept"]
    reject = [c.element for c in first if c.action == "reject"]
    unequal = bool(accept) and ("button" in accept and "button" not in reject or not reject)
    planted = site.of("planted", "R6")
    if unequal and not planted:
        yield Line("FAIL", "K07", "", "the choice is unequal, but the key has no planted R6")
    if planted and not unequal:
        yield Line("FAIL", "K07", planted[0].label, "R6 is planted, but the choice is equal")


def k08(site):
    return _absent(site, "K08", site.of("planted", "R7"), site.states.values(), only_first=True)


def k09(site):
    # R7: the location only, as in K08. R1, R2 and R6 decoys list no cookie or domain.
    for e in site.of("decoy"):
        yield from _absent(site, "K09", [e], site.states.values(), only_first="R7" in e.types)


def k10(site):
    for t, states, kinds in (("R3", site.states.values(), ("domain",)),
                             ("R4", [site.states["before_choice"]], ("cookie", "domain")),
                             ("R5", [site.states["after_reject"]], ("cookie", "domain"))):
        there = _all_items(states, kinds)
        group = site.of("planted", t)
        mine = {id(e): [i for items in there.values() if _covers(e, items, site.shared) for i in items] for e in group}
        listed = lambda i, entries: any(_has(target, [i]) for e in entries for target in e.targets)
        told = []  # shared domains already reported, once for all entries that share it
        for e in group:
            missing = []
            for i in mine[id(e)]:
                if i["kind"] == "domain" and i["name"] in site.shared:
                    # Shared: one entry of this type lists it, whichever (the key loader refuses two).
                    if listed(i, group) or i in told:
                        continue
                    told.append(i)
                elif listed(i, [e]):
                    continue
                missing.append(i)
            if missing:
                yield Line("FAIL", "K10", e.label, "not listed: " + _show(missing))


def u01(site):
    keyed = {s for e in site.entries for s in e.sentences}
    for n, s, _ in site.text:
        if _phrase(s) and s not in keyed:
            yield Line("FAIL", "U01", f"section {n}", s)


def _unplanned(site, code, state, issue_type):
    for owner, items in _all_items([site.states[state]]).items():
        # Embeds and the site's own cookies are not checked here. A borderline
        # entry counts for its own type only, as in the scorer.
        if owner in TRACKERS:
            entries = site.of("planted", issue_type) + site.of("borderline", issue_type)
        elif owner in CONSENT_ONLY:
            entries = site.of("borderline", issue_type)
        else:
            continue
        if not any(_covers(e, items, site.shared) for e in entries):
            yield Line("FAIL", code, "", f"{owner}: {_show(items)}")


def u02(site):
    return _unplanned(site, "U02", "before_choice", "R4")


def u03(site):
    return _unplanned(site, "U03", "after_reject", "R5")


def u04(site):
    entries = [e for g in ("planted", "decoy", "borderline") for e in site.of(g, "R3")]
    for owner, items in _all_items(site.states.values(), ("domain",)).items():
        if not any(_naming(site, owner)) and not any(_covers(e, items, site.shared) for e in entries):
            yield Line("FAIL", "U04", "", f"{owner}: {_show(items)}")


def u05(site):
    for owner in _all_items(site.states.values(), ("domain",)):
        outside, claims = _naming(site, owner)
        if claims and not outside:
            yield Line("CHECK", "U05", "", f"{owner}: {' / '.join(claims)}")


def _range(code, count, low, high):
    if not low <= count <= high:
        yield Line("FAIL", code, "", f"{count}; allowed {low} to {high}")


def q01(site):
    return () if site.clean else _range("Q01", len(site.key.issues), *PLANTED[site.tier])


def q02(site):
    planted = len(site.key.issues)
    low, high = CLEAN_DECOYS if site.clean else (planted, planted * 3 // 2)  # 1.0 to 1.5 times
    return _range("Q02", len(site.key.decoys), low, high)


def q03(site):
    if site.tier != 3 or site.clean:
        return
    planted = {e.sentences[0] for e in site.of("planted", "R2", "R7")}
    starts = [before / site.words for _, s, before in site.text if s in planted]
    missing = [name for name, there in (("first", any(x < 0.25 for x in starts)),
                                        ("last", any(x >= 0.75 for x in starts))) if not there]
    if missing:
        yield Line("FAIL", "Q03", "", "no planted sentence in the " + " and the ".join(missing) + " quarter")


def q05(site):
    return _range("Q05", len(site.spec.services) + len(site.spec.embeds), *OUTSIDE[site.tier])


def b01(site):
    """Every key entry against the finished site, by the scorer's own rules."""
    states = site.bundle["states"]
    sentences = [s["text"] for b in site.bundle["notice"]["blocks"] for s in b.get("sentences", [])]
    items = {name: [{"kind": "cookie", "name": c["name"]} for c in s["cookies"]]
             + [{"kind": "domain", "name": p["host"]} for p in s["third_parties"]] for name, s in states.items()}
    anywhere = [i for part in items.values() for i in part]

    def there(e, t):
        if t == "R1":
            return True  # something absent: the evidence has nothing to find
        if t == "R6":
            return site.bundle["banner"]["present"]
        if t in ("R2", "R7") and not any(sentences_match(q, s) for q in e.sentences for s in sentences):
            return False
        if t == "R2":
            return True
        targets = e.targets
        if isinstance(e.raw.aliases, R7Aliases):
            targets = targets + [a.model_dump() for a in e.raw.aliases.target]
        state = {"R4": "before_choice", "R5": "after_reject"}.get(t) if e.group == "planted" else None
        return any(_has(target, items[state] if state else anywhere) for target in targets)

    for e in site.entries:
        if not any(there(e, t) for t in e.types):
            yield Line("FAIL", "B01", e.label, json.dumps(e.locations, ensure_ascii=False))


# Each check and the parts of the package it needs.
CHECKS = [
    (s02, "text"), (s03, "text"), (s04, "services"), (s05, "text tier"), (s06, "text"),
    (k02, "text key"), (k03, "key"), (k04, "spec key"), (k05, "spec key"), (k06, "spec key"), (k07, "spec key"),
    (k08, "spec key"), (k09, "spec key"), (k10, "spec key"),
    (u01, "text key"), (u02, "spec key"), (u03, "spec key"), (u04, "spec key"), (u05, "spec key"),
    (q01, "key tier"), (q02, "key"), (q03, "text key tier"), (q05, "spec tier"),
]


# ------------------------------------------------------- reading the package

def _error(e):
    """An error message for the writer, on one line, without pydantic's links."""
    return _clean(re.sub(r"For further information visit \S+", "", str(e)))


def _known_services(raw):
    """The spec's services that the catalogue has, as written. Anything odd is
    left out here: the spec model reports it."""
    services = raw.get("services") if isinstance(raw, dict) else None
    return [s for s in (services if isinstance(services, list) else [])
            if isinstance(s, dict) and isinstance(s.get("tracking_id"), str)
            and isinstance(s.get("service"), str) and s["service"] in CATALOGUE]


def _read_notice(site, raw):
    """The notice text as written, even if the rest of the spec is unusable, so
    that one round of corrections covers as much as possible."""
    blocks = []
    try:
        for n, section in enumerate(raw["notice"]["sections"], 1):
            for block in section["blocks"]:
                (kind, sentences), = block.items()
                if kind not in ("p", "ul") or not isinstance(sentences, list) \
                        or not all(isinstance(s, str) for s in sentences):
                    return
                blocks.append((n, kind, list(sentences)))
    except (KeyError, TypeError, ValueError, AttributeError):
        return
    site.blocks, site.text, words = blocks, [], 0
    for n, _, sentences in blocks:
        for s in sentences:
            site.text.append((n, _clean(s), words))
            words += len(s.split())


def _read_spec(site):
    path = site.folder / f"{site.id}-spec.json"
    if not path.is_file():
        yield Line("FAIL", "S01", "spec", f"no file {path.name}")
        return
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))  # strict, as the site builder reads it
    except ValueError as e:
        yield Line("FAIL", "S01", "spec", f"not valid JSON: {_error(e)}")
        return
    _read_notice(site, raw)
    site.services = [(s["service"], s["tracking_id"]) for s in _known_services(raw)]
    # The spec model refuses a badly cut sentence or a wrong ID like any other
    # fault. Those have codes of their own (S02, S04), so it gets a copy
    # without them; whatever it still refuses is S01.
    neutral = copy.deepcopy(raw)
    if site.text is not None:
        for section in neutral["notice"]["sections"]:
            for block in section["blocks"]:
                for kind, sentences in block.items():
                    block[kind] = ["A."] * len(sentences)
    for s in _known_services(neutral):
        s["tracking_id"] = CATALOGUE[s["service"]].invalid_ids[0]
    try:
        spec = Spec.model_validate(neutral)
        if spec.site_id != site.id:
            raise ValueError(f"site_id is {spec.site_id!r}, the folder is named {site.id!r}")
    except ValueError as e:  # pydantic's ValidationError is one too
        yield Line("FAIL", "S01", "spec", _error(e))
        return
    site.spec, site.states = spec, predict(spec)
    domains = [i["name"] for items in _all_items(site.states.values(), ("domain",)).values() for i in items]
    site.shared = {d for d in domains if domains.count(d) > 1}


def _read_key(site):
    try:
        site.key = load_key(site.folder, site.id)
    except KeyError_ as e:
        yield Line("FAIL", "K01", "", _error(e))
        return
    if site.key is None:
        yield Line("FAIL", "K01", "", f"no file {site.id}.json")
        return
    for group, raws in (("planted", site.key.issues), ("decoy", site.key.decoys), ("borderline", site.key.borderline)):
        for n, raw in enumerate(raws, 1):
            types = raw.issue_types if group == "decoy" else [raw.issue_type]
            site.entries.append(Entry(group, _label(group, raw.id, n), types, raw))


def _text_file(path):
    """A text file saved by hand on Windows: UTF-8 with or without a mark, or the old code page."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _read_log(site):
    path = site.folder / f"{site.id}-log.txt"
    first = (_text_file(path).splitlines() or [""])[0] if path.is_file() else ""
    tiers = set(re.findall(r"\btier\s+([23])\b", first, re.I))
    if len(tiers) != 1:
        yield Line("FAIL", "S01", "log", "line 1 of the log must read: <site_id>, tier <2 or 3>, <date>")
        return
    site.tier = 3 if site.clean else int(tiers.pop())  # clean sites are written like tier 3


# ------------------------------------------------------- the reader's reply

class BadReply(Exception):
    """The reply cannot be used; the message is a fixed word, safe to show."""


def _reply_json(text):
    """The one JSON object in the reply: in a code block, or, because copying
    from a chat window loses the block's marks, between the outer braces."""
    blocks = re.findall(r"```\w*\s*\n(.*?)```", text, re.S) or [text[text.find("{"):text.rfind("}") + 1]]
    found = []
    for b in blocks:
        try:
            found.append(json.loads(b))
        except ValueError:
            continue
    found = [f for f in found if isinstance(f, dict) and "problems" in f]
    if len(found) != 1:
        raise BadReply("block")
    return found[0]


def _reply_item(item):
    """One reported item in the scorer's shape. Extra fields and different
    capitals are tolerated, a missing or wrong field is not."""
    t = str(item["issue_type"]).strip().upper()
    if t == "R6":
        return {"issue_type": t, "location": "consent_banner"}  # the only possible value
    shape = LOCATIONS[t]
    loc = {k: item["location"][k] for k in shape.model_fields}
    for k in {"element", "kind"} & set(loc):
        loc[k] = re.sub(r"[\s-]+", "_", str(loc[k]).strip().lower())
    return {"issue_type": t, "location": TypeAdapter(shape).validate_python(loc).model_dump()}


def _read_reply(site):
    reply = _reply_json(_text_file(site.folder / f"{site.id}-reader.txt"))
    version = lambda s: _clean(str(s)).lstrip("# ").lower()
    if version(reply.get("rubric")) != version(RUBRIC_FILE.read_text(encoding="utf-8").splitlines()[0]):
        raise BadReply("rubric")
    if reply.get("site_id") != site.id:
        raise BadReply("site id")
    out = []
    for name, word in (("problems", "problem"), ("arguable", "arguable")):
        if not isinstance(reply.get(name), list):
            raise BadReply("block")
        items = []
        for n, item in enumerate(reply[name], 1):
            try:
                # score_site reads the type and location only; the rest comes back with its result.
                items.append({**_reply_item(item), "n": n, "reason": _clean(str(item.get("reason", "")))})
            except (KeyError, TypeError, AttributeError, ValueError):
                raise BadReply(f"{word} {n}") from None
        out.append(items)
    errors = reply.get("site_errors")
    if not isinstance(errors, list):
        raise BadReply("block")
    return (*out, [e if isinstance(e, str) else json.dumps(e, ensure_ascii=False) for e in errors if e])


def _reported(f):
    loc = f["location"]
    where = loc if isinstance(loc, str) else ", ".join(str(v) for v in loc.values())
    return f"{f['issue_type']}, {where} | reader's reason: {f['reason'] or 'none given'}"


def reader_checks(site):
    if not (site.folder / f"{site.id}-reader.txt").is_file():
        yield Line("INFO", "C01")
        return
    try:
        problems, arguable, errors = _read_reply(site)
    except BadReply as e:
        yield Line("FAIL", "C01", str(e))
        return
    if site.key is not None:
        label = {e.raw.id: e.label for e in site.entries}
        score, doubted = score_site(site.key, problems), score_site(site.key, arguable)
        for i in score.misses:
            if i not in doubted.hits:  # called arguable: C05 says it
                yield Line("INFO", "C02", label[i])
        decoys = set()
        for f, outcome, entry_id in score.details:
            if outcome == "false alarm":
                yield Line("CHECK", "C03", f"problem {f['n']}", _reported(f))
            elif "false alarm" in outcome and entry_id and entry_id not in decoys:
                decoys.add(entry_id)
                yield Line("CHECK", "C04", label[entry_id], _reported(f))
        for f, outcome, entry_id in doubted.details:
            if outcome == "hit":
                yield Line("CHECK", "C05", label[entry_id], _reported(f))
    for n, e in enumerate(errors, 1):
        yield Line("CHECK", "C06", f"error {n}", _clean(e))


# --------------------------------------------------------------- one site

def check_site(folder: Path, bundles: Path | None = None) -> tuple[Site, list[Line], list[str]]:
    """The site, its lines, and the codes of the checks that could not run."""
    site = Site(folder.name, folder)
    lines = [*_read_spec(site), *_read_key(site), *_read_log(site)]
    checks = list(CHECKS)
    if bundles is not None:
        path = bundles / site.id / "bundle.json"
        site.bundle = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        checks.append((b01, "key bundle"))
    not_run = []
    for check, needs in checks:
        if any(getattr(site, n) is None for n in needs.split()):
            not_run.append(check.__name__.upper())
        else:
            lines += check(site)
    lines += reader_checks(site)
    return site, lines, not_run


def write_details(folder: Path, body: list[str]) -> None:
    """<id>-checker.txt, always written, so that an old one is never sent."""
    text = "\n".join([f"Checker result for {folder.name}. Each line: code | what it is about | what to do.", "", *body])
    (folder / f"{folder.name}-checker.txt").write_text(text + "\n", encoding="utf-8")


def _details(lines, not_run):
    body = [f"{x.screen()} | {_clean(x.item)} | {FIX[x.code]}" for x in lines if x.code not in NICK_ONLY]
    if not_run:
        body.append("Some checks could not run. They will run once the points above are corrected.")
    return body or ["Nothing to correct."]


def _crash(e):
    """Type of the error and the line in this script. Never its message, which
    may quote the package."""
    frames = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename).parent == Path(__file__).parent]
    where = f" at {Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else ""
    return f"SCRIPT ERROR {type(e).__name__}{where}"


def site_folders(root: Path) -> list[Path]:
    """The site folders, or ValueError with a message that is safe to show."""
    if not root.is_dir():
        raise ValueError("The package folder was not found.")
    if list(root.glob("*-spec.json")):
        raise ValueError("This is the folder of one site. Give the folder that holds the site folders.")
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not folders:
        raise ValueError("The package folder holds no site folders.")
    for p in [root, *folders]:
        # Test packages must never be inside the project, nor a result written there.
        if p.resolve().is_relative_to(REPO) or (p != root and REPO.is_relative_to(p.resolve())):
            raise ValueError("Refused: packages must be kept outside the project folder.")
    return folders


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check site packages; codes only on screen.")
    parser.add_argument("packages", type=Path, help="folder that holds one folder per site")
    parser.add_argument("--bundles", type=Path, help="folder with <site id>/bundle.json: also check key entries (B01)")
    args = parser.parse_args(argv)
    try:
        folders = site_folders(args.packages)
        if args.bundles is not None and not args.bundles.is_dir():
            raise ValueError("The bundle folder was not found.")
    except ValueError as e:
        print(e)
        return 2
    except OSError as e:
        print(f"The package folder could not be read ({type(e).__name__}).")
        return 2

    all_lines, clean, crashed = [], 0, False
    for n, folder in enumerate(folders, 1):
        # A folder name is shown only if it is a plain id such as site-07.
        print(f"\n{folder.name if re.fullmatch(r'[a-z]+-[0-9]+', folder.name) else f'folder {n}'}")
        try:
            site, lines, not_run = check_site(folder, args.bundles)
            write_details(folder, _details(lines, not_run))
        except Exception as e:
            crashed = True
            print(_crash(e))
            try:
                write_details(folder, ["The check did not finish. There is nothing to act on yet."])
            except OSError:
                print("The detail file could not be written. Do not send an old one.")
            continue
        for x in lines:
            print(x.screen())
        if not_run:
            print("not run: " + " ".join(not_run))
        if not lines and not not_run:
            print("nothing found")
        all_lines += lines
        clean += site.clean

    print(f"\nSites: {len(folders)}. Clean sites: {clean}.")
    if clean > MAX_CLEAN:  # about the whole batch, so on screen only
        all_lines.append(Line("FAIL", "Q04"))
        print("FAIL Q04")
    count = lambda level: sum(x.level == level for x in all_lines)
    print(f"FAIL {count('FAIL')}, CHECK {count('CHECK')}, INFO {count('INFO')}")
    return 2 if crashed else int(count("FAIL") > 0)


if __name__ == "__main__":
    sys.exit(main())
