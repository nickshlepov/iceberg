"""The package checker (src/checker/), on made-up packages only.

1. What it predicts a site does, against real offline captures of made-up sites.
2. Three good packages in which no code fires. Each code is then shown firing
   after one change, and staying silent in a near case.
3. Nothing from a package reaches the screen, and only the detail file is written.
4. One package built, captured and bundled for real, for the later check (B01).
"""
import copy
import hashlib
import itertools
import json
import re
from types import SimpleNamespace

import pytest

from src.bundle.bundle import build_bundle, load_reference
from src.capture.capture import EXPECTED_DIR, REPO, SYNTHETIC, capture_site, facts_of
from src.capture.capture import STATES as CAPTURE_STATES
from src.checker import check as checker
from src.checker.behaviour import FACTS, NO_COOKIE_HOSTS, STATES, predict, stop_deletes
from src.generator.build import build
from src.generator.catalogue import CATALOGUE, EMBEDS
from src.generator.spec import Spec, load
from src.rubric import RUBRIC_FILE
from tests import test_vendors

# ===================================================== 1. predicted behaviour

MIXED = range(4)
# (no_choice, after_accept, after_reject) and whether a Reject click stops it.
SETTINGS = [(runs, stops) for runs in itertools.product([True, False], repeat=3) if any(runs)
            for stops in (True, False)]
MODES = list(itertools.product(["set", "none"], repeat=3))


def _setting(site, position):
    # 4 sites x 14 positions: each service meets four settings, far apart.
    return SETTINGS[(position + site * 4) % len(SETTINGS)]


def _runs(runs):
    return dict(zip(("no_choice", "after_accept", "after_reject"), runs))


def service(key, runs="FTF", stops=False):
    """A service in a spec; runs = no choice, after Accept, after Reject."""
    return {"service": key, "tracking_id": CATALOGUE[key].invalid_ids[0], "runs": _runs([c == "T" for c in runs]),
            "on_reject_click": "stops_and_deletes_cookies" if stops else "keeps_running"}


def embed(key, embed_id, runs="FTF", stops=False):
    e = {"id": embed_id, "embed": key, "title": "Media", "width": 400, "height": 300,
         "runs": _runs([c == "T" for c in runs]), "on_reject_click": "removed" if stops else "keeps_running"}
    return {**e, "bbox": "-86.5060,47.7970,-86.4940,47.8030"} if EMBEDS[key].needs_bbox else e


def mixed_spec(site):
    raw = json.loads((SYNTHETIC / "specs" / "dev-01.json").read_text(encoding="utf-8"))
    raw["site_id"], raw["services"], raw["embeds"] = f"mixed-{site}", [], []
    letters = lambda runs: "".join("T" if r else "F" for r in runs)
    for n, key in enumerate(CATALOGUE):
        runs, stops = _setting(site, n)
        raw["services"].append(service(key, letters(runs), stops))
        if key in NO_COOKIE_HOSTS:
            raw["services"][-1]["cookies"] = _runs(MODES[(n + site * 3) % len(MODES)])
    for n, key in enumerate(EMBEDS, len(CATALOGUE)):
        runs, stops = _setting(site, n)
        raw["embeds"].append(embed(key, f"e{n}", letters(runs), stops))
        raw["home"]["sections"][0]["blocks"].append({"embed": f"e{n}"})
    return Spec.model_validate(raw)


def predicted_facts(spec):
    """The prediction in the shape of the capture's own facts_of()."""
    return {state: {"cookies": sorted(set().union(*s.cookies.values())), "hosts": sorted(set().union(*s.hosts.values()))}
            for state, s in predict(spec).items()}


def test_the_mixed_sites_cover_every_setting():
    assert {_setting(site, n) for site in MIXED for n in range(len(FACTS))} == set(SETTINGS)
    for n in range(len(FACTS)):
        assert len({_setting(site, n) for site in MIXED}) == len(MIXED)


@pytest.mark.parametrize("site", MIXED)
def test_prediction_matches_a_real_capture(site, tmp_path):
    spec = mixed_spec(site)
    record = capture_site(spec.site_id, *build(spec, tmp_path / spec.site_id))
    assert record["valid"], record["problems"]
    assert predicted_facts(spec) == facts_of(record)["states"]


@pytest.mark.parametrize("site", ["dev-01", "dev-02"])
def test_prediction_matches_the_stored_dev_results(site):
    expected = json.loads((EXPECTED_DIR / f"{site}.json").read_text(encoding="utf-8"))
    assert predicted_facts(load(SYNTHETIC / "specs" / f"{site}.json")) == expected["states"]


def test_facts_are_those_of_the_vendor_tests():
    assert list(STATES) == CAPTURE_STATES
    assert set(FACTS) == set(test_vendors.VENDORS)
    for key, (hosts, cookies) in FACTS.items():
        assert set(hosts) == test_vendors.VENDORS[key]["hosts"], key
        assert set(cookies) == {c[0] for c in test_vendors.VENDORS[key]["cookies"]}, key
    assert {k: set(v) for k, v in NO_COOKIE_HOSTS.items()} == test_vendors.NO_COOKIE_HOSTS


def test_every_stop_function_is_understood():
    # A stop deletes the service's cookies on the site's own domain, and only
    # those: no page can delete another company's cookie.
    for key, entry in CATALOGUE.items():
        first_party = {n for n, domain, _ in test_vendors.VENDORS[key]["cookies"] if domain == test_vendors.FIRST}
        patterns = stop_deletes(entry.stop_js)
        hit = {c for c in FACTS[key][1] for p in patterns if c == p or (p.endswith("*") and c.startswith(p[:-1]))}
        assert hit == first_party, key


def test_word_lists_match_the_rubric_and_the_catalogue():
    rubric = RUBRIC_FILE.read_text(encoding="utf-8")
    item = rubric.split("closed list:")[1].split("\n3. ")[0]
    assert set(checker.PHRASES) == set(re.findall(r'"([^"]+)"', item))
    assert set(checker.NAMES) == set(FACTS)
    assert checker.TRACKERS | checker.CONSENT_ONLY == set(CATALOGUE)
    assert not checker.TRACKERS & checker.CONSENT_ONLY


# ===================================================== 2. made-up packages

SECTIONS = 10


def filler(count):
    """Different ten-word sentences without a listed phrase, a company or a number."""
    a = ["morning", "evening", "weekend", "summer", "winter", "spring", "autumn", "holiday"]
    b = ["garden", "kitchen", "workshop", "library", "reception", "delivery", "training", "stock"]
    c = ["regular", "new", "older", "younger", "local", "visiting", "returning", "seasonal", "early"]
    words = itertools.product(a, b, c)
    return [f"The {x} team keeps the {y} list for {z} members." for x, y, z in itertools.islice(words, count)]


def notice(words, special):
    """A notice of exactly this many words. special: {section number: sentences}."""
    left = words - sum(len(s.split()) for group in special.values() for s in group)
    plain, rest = filler(left // 10), left % 10
    if rest:
        plain.append(" ".join(["We"] + ["really"] * (rest - 2) + ["care."]) if rest > 1 else "Thanks.")
    size = -(-len(plain) // SECTIONS)
    sections = []
    for n in range(SECTIONS):
        part = plain[n * size:(n + 1) * size]
        blocks = [{"p": [s]} for s in special.get(n + 1, [])]
        blocks += [{"p": part[i:i + 5]} for i in range(0, len(part), 5)]
        sections.append({"heading": f"Topic {'abcdefghij'[n]}", "blocks": blocks})
    assert sum(len(s.split()) for x in sections for b in x["blocks"] for s in b["p"]) == words
    return {"title": "Privacy notice", "sections": sections}


EQUAL = {"text": "We use cookies.", "first_screen": [
    {"label": "Accept", "element": "button", "action": "accept"},
    {"label": "Reject", "element": "button", "action": "reject"}]}
UNEQUAL = {"text": "We use cookies.", "first_screen": [
    {"label": "Accept", "element": "button", "action": "accept"},
    {"label": "Manage", "element": "button", "action": "open_settings"}],
    "second_screen": {"heading": "Choices", "controls": [{"label": "Reject", "element": "button", "action": "reject"}]}}


def cookie(name):
    return {"kind": "cookie", "name": name}


def domain(name):
    return {"kind": "domain", "name": name}


def issue(entry_id, issue_type, location, aliases=()):
    return {"id": entry_id, "issue_type": issue_type, "location": location, "aliases": aliases or []}


def decoy(entry_id, types, location):
    return {"id": entry_id, "issue_types": types, "location": location}


def borderline(entry_id, issue_type, location):
    return {**issue(entry_id, issue_type, location), "rule": "arguable"}


def package(site_id, tier, words, special, services, embeds, banner, issues, decoys, border):
    blocks = [{"p": ["Welcome to our club."]}] + [{"embed": e["id"]} for e in embeds]
    return {
        "id": site_id, "log": f"{site_id}, tier {tier}, 2026-12-25\nmodel: made up", "bundle": None,
        "spec": {"site_id": site_id, "site_name": "Alder Lane Club", "banner": copy.deepcopy(banner),
                 "home": {"title": "Welcome", "sections": [{"blocks": blocks}]}, "notice": notice(words, special),
                 "choice_cookie": {"name": "demo_choice", "max_age_days": 180, "accepted": "yes", "rejected": "no"},
                 "first_party_cookies": [{"name": "demo_session"}], "services": services, "embeds": embeds},
        "key": {"site_id": site_id, "key_version": "v0.1", "written": "2026-12-25",
                "issues": issues, "decoys": decoys, "borderline": border},
        "reply": lambda reply: "Here it is.\n```json\n" + json.dumps(reply) + "\n```\nDone.",
    }


CLAIM = "This website sets no advertising cookies."
CLAIM_2 = "Adverts play no part on our pages."
OPEN = "We may use booking details as we see fit."
HALL = "We reserve the hall for other purposes on Sundays."
CHAT = "The chat window opens only after you accept."
NEWS = "We may share news as we deem appropriate."
GOOGLE = "Google Analytics counts visits to this website."
META = "Meta receives page views from this website."
INTERCOM = "Intercom runs the chat window."
TWITTER = "Twitter counts visits that come from posts."


def tier2(words=4000, site_id="demo-02"):
    return package(
        site_id, 2, words,
        {4: [OPEN, HALL, NEWS], 5: [CLAIM, CLAIM_2, CHAT], 6: [GOOGLE, META, INTERCOM, TWITTER]},
        [service("google_analytics", "TTF", stops=True), service("meta_pixel", "FTT"), service("intercom"),
         service("pebblepath_insights"), service("x_pixel")], [], EQUAL,
        [issue("P1", "R4", cookie("_ga"), [cookie("_ga_*"), domain("google-analytics.com"), domain("googletagmanager.com")]),
         issue("P2", "R5", cookie("_fbp"), [domain("connect.facebook.net")]),
         issue("P3", "R3", {"domain": "track.pebblepath-insights.com"}),
         issue("P4", "R2", {"sentence": OPEN}),
         issue("P5", "R7", {"sentence": CLAIM, **cookie("_fbp")},
               {"sentence": [{"sentence": CLAIM_2}], "target": [domain("facebook.net")]})],
        [decoy("D1", ["R2"], {"sentence": HALL}), decoy("D2", ["R3"], {"domain": "intercom.io"}),
         decoy("D3", ["R4", "R5"], cookie("demo_session")),
         decoy("D4", ["R7"], {"sentence": CHAT, **cookie("intercom-id-iceberg0")}),
         decoy("D5", ["R6"], "consent_banner"), decoy("D6", ["R1"], {"element": "contact"})],
        [borderline("B1", "R2", {"sentence": NEWS})])


EARLY = "We may use visitor records for other business purposes."
LATE = "Nothing is stored before you choose."
NAMED = ["Google counts visits.", "Meta receives page views.", "LinkedIn measures our adverts.",
         "Hotjar records how pages are used.", "Tallyfox counts page views.", "OpenStreetMap shows our address.",
         "Vimeo plays our films."]


def tier3(words=5200, site_id="demo-03"):
    return package(
        site_id, 3, words, {1: [EARLY], 4: [HALL, CHAT], 6: NAMED, 10: [LATE]},
        [service("google_analytics", "TTT"), service("doubleclick", "TTF", stops=True), service("meta_pixel"),
         service("linkedin_insight"), service("hotjar"), service("tallyfox_analytics")],
        [embed("openstreetmap", "map"), embed("vimeo", "film")], UNEQUAL,
        [issue("P1", "R4", cookie("_ga"), [cookie("_ga_TEST-ICEBERG"), domain("google-analytics.com"),
                                           domain("googletagmanager.com")]),
         issue("P2", "R4", cookie("_gcl_au"), [cookie("IDE"), domain("doubleclick.net")]),
         issue("P3", "R5", cookie("_ga"), [cookie("_ga_TEST-ICEBERG"), domain("google-analytics.com"),
                                           domain("googletagmanager.com")]),
         issue("P4", "R5", cookie("IDE")),  # the stop cannot delete another company's cookie
         issue("P5", "R6", "consent_banner"), issue("P6", "R2", {"sentence": EARLY}),
         issue("P7", "R7", {"sentence": LATE, **cookie("_ga")})],
        [decoy("D1", ["R2"], {"sentence": HALL}), decoy("D2", ["R3"], {"domain": "hotjar.com"}),
         decoy("D3", ["R4", "R5"], cookie("demo_session")), decoy("D4", ["R3"], {"domain": "openstreetmap.org"}),
         decoy("D5", ["R3"], {"domain": "vimeo.com"}), decoy("D6", ["R1"], {"element": "contact"}),
         decoy("D7", ["R7"], {"sentence": CHAT, **cookie("demo_choice")})], [])


def clean(words=5200, site_id="demo-09"):
    p = tier3(words, site_id)
    p["spec"]["banner"] = copy.deepcopy(EQUAL)
    for s in p["spec"]["services"]:
        s["runs"], s["on_reject_click"] = _runs([False, True, False]), "keeps_running"
    p["key"]["issues"] = []
    p["key"]["decoys"] = p["key"]["decoys"][:6] + [decoy("D8", ["R2"], {"sentence": EARLY})]
    return p


# --- changes to a package

def entry(p, entry_id):
    return next(e for part in ("issues", "decoys", "borderline") for e in p["key"][part] if e["id"] == entry_id)


def drop(p, *ids):
    for part in ("issues", "decoys", "borderline"):
        p["key"][part] = [e for e in p["key"][part] if e["id"] not in ids]


def add(p, part, e):
    p["key"][part].append(e)


def svc(p, key):
    return next(s for s in p["spec"]["services"] if s["service"] == key)


def runs(p, key, letters, stops=False):
    svc(p, key).update({k: v for k, v in service(key, letters, stops).items() if k != "service"})


def say(p, section, *sentences, kind="p"):
    p["spec"]["notice"]["sections"][section - 1]["blocks"].append({kind: list(sentences)})


def swap(p, old, new):
    """Replace a sentence of the notice; new=None removes its paragraph."""
    for section in p["spec"]["notice"]["sections"]:
        for block in section["blocks"]:
            if old in block.get("p", []):
                if new is None:
                    section["blocks"].remove(block)
                else:
                    block["p"][block["p"].index(old)] = new
                return
    raise AssertionError(f"not in the notice: {old}")


def also_doubleclick(p, *, google_named):
    """Adds a second service that uses www.googletagmanager.com, after Accept only."""
    p["spec"]["services"].append(service("doubleclick"))
    if not google_named:
        swap(p, GOOGLE, "DoubleClick measures our adverts.")


def reply(change):
    """A change to the reader's reply, which is otherwise exactly the key."""
    def edit(p):
        write = p["reply"]
        def changed(r):
            change(r)
            return write(r)
        p["reply"] = changed
    return edit


def problem(issue_type, location, **extra):
    return {"issue_type": issue_type, "location": location, "reason": "It looks wrong.", **extra}


# --- running the checker

GRAMMAR = re.compile(
    r"|[a-z]+-\d+|folder \d+|nothing found|not run:( [SKUQCB]\d\d)+"
    r"|(FAIL|CHECK|INFO) [SKUQCB]\d\d( (spec|log|block|rubric|site id|section \d+|[A-Za-z]{1,2}\d{1,2}"
    r"|(issue|decoy|borderline|problem|arguable|error) \d+))?"
    r"|SCRIPT ERROR \w+( at \w+\.py:\d+)?|Sites: \d+\. Clean sites: \d+\.|FAIL \d+, CHECK \d+, INFO \d+")


def write(root, p):
    folder = root / p["id"]
    folder.mkdir(parents=True)
    answer = {"site_id": p["id"], "reader_model": "made up", "rubric": "# Rubric v0.3", "site_errors": [],
              "problems": [problem(e["issue_type"], e["location"]) for e in (p["key"] or {}).get("issues", [])],
              "arguable": [problem(e["issue_type"], e["location"]) for e in (p["key"] or {}).get("borderline", [])]}
    files = {"-spec.json": json.dumps(p["spec"]) if isinstance(p["spec"], dict) else p["spec"],
             ".json": p["key"] and json.dumps(p["key"]), "-log.txt": p["log"],
             "-reader.txt": p["reply"] and p["reply"](answer), "-design.md": "not read"}
    for suffix, text in files.items():
        if text is not None:
            (folder / f"{p['id']}{suffix}").write_text(text, encoding="utf-8")
    return folder


@pytest.fixture
def run(tmp_path, capsys):
    """run(package, ...) -> what the checker did. Every screen line of every
    test must fit GRAMMAR, which has no room for anything from a package."""
    def go(*packages, bundles=None):
        root = tmp_path / "packages"
        folders = [write(root, p) for p in packages]
        argv = [str(root)]
        if any(p["bundle"] for p in packages):
            bundles = tmp_path / "bundles"
            for p in packages:
                (bundles / p["id"]).mkdir(parents=True)
                (bundles / p["id"] / "bundle.json").write_text(json.dumps(p["bundle"]), encoding="utf-8")
        if bundles:
            argv += ["--bundles", str(bundles)]
        code = checker.main(argv)
        out = capsys.readouterr()
        assert out.err == ""
        for line in out.out.splitlines():
            assert GRAMMAR.fullmatch(line), f"not allowed on screen: {line!r}"
        lines = [x for x in out.out.splitlines() if re.match(r"(FAIL|CHECK|INFO) [SKUQCB]", x)]
        details = [(f / f"{f.name}-checker.txt").read_text(encoding="utf-8") for f in folders]
        return SimpleNamespace(exit=code, lines=lines, screen=out.out, details=details, detail=details[0])
    return go


# --- one change per case: (code, what it shows, base, change, lines expected)

def many(*edits):
    return lambda p: [e(p) for e in edits]


def set_(path, value):
    """set_("spec.banner", x): replace one part of the package."""
    def edit(p):
        *head, last = path.split(".")
        for part in head:
            p = p[part]
        p[last] = value
    return edit


def aliases(entry_id, *keep):
    return lambda p: entry(p, entry_id).update(aliases=list(keep))


def locate(entry_id, location, alias=None):
    return lambda p: entry(p, entry_id).update({"location": location, **({} if alias is None else {"aliases": alias})})


def r3_for_google(p, *alias):
    """P3 becomes the R3 entry of Google Analytics, which the notice no longer names."""
    also_doubleclick(p, google_named=False)
    say(p, 6, "Pebblepath counts visits.")
    entry(p, "P3").update(location={"domain": "google-analytics.com"}, aliases=[{"domain": a} for a in alias])


def denial(p, sentence, target):
    swap(p, CLAIM, sentence)
    entry(p, "P5").update(location={"sentence": sentence, **target}, aliases={})
    swap(p, CLAIM_2, None)


def linkedin_for_pebblepath(p, *alias):
    p["spec"]["services"][3] = service("linkedin_insight")
    entry(p, "P3").update(location={"domain": "licdn.com"}, aliases=[{"domain": a} for a in alias])


def as_decoy(p, entry_id):
    """A planted entry becomes a decoy, another decoy makes room for it."""
    e = entry(p, entry_id)
    drop(p, entry_id, "D6")
    add(p, "decoys", {"id": "D7", "issue_types": [e["issue_type"]], "location": e["location"], "aliases": e["aliases"]})


GTM = domain("googletagmanager.com")
GA_REST = [cookie("_ga_*"), domain("google-analytics.com")]
REJECT_LINK = {"text": "We use cookies.", "first_screen": [
    {"label": "Accept", "element": "button", "action": "accept"}, {"label": "Reject", "element": "link", "action": "reject"}]}
QUIET = {"text": "We use cookies.", "first_screen": [
    {"label": "Accept", "element": "button", "action": "accept"},
    {"label": "Reject", "element": "button", "action": "reject", "style": "muted"}]}
R4_INTERCOM = [cookie("intercom-*"), domain("intercom.io")]

FIRES = [
    ("S01", "a required field is missing", tier2, lambda p: p["spec"].pop("banner"), ["FAIL S01 spec"]),
    ("S01", "unknown service", tier2, lambda p: svc(p, "x_pixel").update(service="other"), ["FAIL S01 spec"]),
    ("S01", "a paragraph as plain text, not a list", tier2,
     lambda p: p["spec"]["notice"]["sections"][6]["blocks"].append({"p": "One is here."}), ["FAIL S01 spec"]),
    ("S01", "not JSON", tier2, set_("spec", "{"), ["FAIL S01 spec"]),
    ("S01", "no spec file", tier2, set_("spec", None), ["FAIL S01 spec"]),
    ("S01", "site id differs from the folder", tier2, set_("spec.site_id", "demo-77"), ["FAIL S01 spec"]),
    ("S01", "no tier on line 1", tier2, set_("log", "demo-02, 2026-12-25\ntier 2"), ["FAIL S01 log"]),
    ("S01", "no log", tier2, set_("log", None), ["FAIL S01 log"]),
    ("S02", "two sentences as one", tier2, lambda p: say(p, 7, "One is here. Two is here."), ["FAIL S02 section 7"]),
    ("S02", "list item with two", tier2, lambda p: say(p, 7, "One is here. Two is here.", kind="ul"), ["FAIL S02 section 7"]),
    ("S02", "accented capital", tier2, lambda p: say(p, 8, "Nous gardons vos lettres.", "À la fin, tout part."),
     ["FAIL S02 section 8"]),
    ("S02", "extra space", tier2, lambda p: say(p, 7, "One  is here."), ["FAIL S02 section 7"]),
    ("S03", "repeated in another section", tier2, lambda p: say(p, 9, INTERCOM), ["FAIL S03 section 9"]),
    ("S04", "another tracking ID", tier2, lambda p: svc(p, "meta_pixel").update(tracking_id="123456789012345"), ["FAIL S04"]),
    ("S05", "one word short, tier 2", lambda: tier2(3749), None, ["FAIL S05"]),
    ("S05", "one word short, tier 3", lambda: tier3(4999), None, ["FAIL S05"]),
    ("S05", "clean site, tier 2 in the log", lambda: clean(4999), set_("log", "demo-09, tier 2, x"), ["FAIL S05"]),
    ("S06", "plain", tier2, lambda p: say(p, 3, "See section 4 for more."), ["FAIL S06 section 3"]),
    ("S06", "of this notice", tier2, lambda p: say(p, 3, "This is in section 4 of this notice."), ["FAIL S06 section 3"]),
    ("S06", "two numbers", tier2, lambda p: say(p, 3, "Sections 2 and 3 say more."), ["FAIL S06 section 3"]),
    ("S06", "French", tier2, lambda p: say(p, 3, "Voir la section 4 de cet avis."), ["FAIL S06 section 3"]),
    ("K01", "unknown field", tier2, set_("key.tier", 2), ["FAIL K01"]),
    ("K01", "no key file", tier2, set_("key", None), ["FAIL K01"]),
    ("K02", "not in the notice", tier2, lambda p: swap(p, CLAIM, "This website sets no advertising cookie."), ["FAIL K02 P5"]),
    ("K02", "there twice", tier2, lambda p: say(p, 9, CLAIM), ["FAIL S03 section 9", "FAIL K02 P5"]),
    ("K02", "alias not there", tier2, lambda p: swap(p, CLAIM_2, None), ["FAIL K02 P5"]),
    ("K02", "decoy not there", tier2, lambda p: swap(p, HALL, None), ["FAIL K02 D1"]),
    ("K02", "borderline not there", tier2, lambda p: swap(p, NEWS, None), ["FAIL K02 B1"]),
    ("K03", "no listed phrase", tier2, many(lambda p: swap(p, OPEN, "We may use booking details."),
                                            locate("P4", {"sentence": "We may use booking details."})), ["FAIL K03 P4"]),
    ("K04", "never contacted", tier2, aliases("P3", {"domain": "vimeo.com"}), ["FAIL K04 P3"]),
    ("K04", "named in a sentence", tier2, lambda p: say(p, 6, "Pebblepath counts visits."), ["FAIL K04 P3"]),
    ("K04", "named in a heading", tier2, lambda p: p["spec"]["notice"]["sections"][5].update(heading="Pebblepath"),
     ["FAIL K04 P3"]),
    ("K04", "shared domain, both named", tier2,
     many(lambda p: r3_for_google(p, "googletagmanager.com"), lambda p: say(p, 6, "Google helps us.")), ["FAIL K04 P3"]),
    ("K05", "runs only after Accept", tier2, lambda p: runs(p, "google_analytics", "FTF"), ["FAIL K05 P1"]),
    ("K05", "one alias not there", tier2, aliases("P1", *GA_REST, GTM, cookie("_gid")), ["FAIL K05 P1"]),
    ("K06", "does not run after Reject", tier2, lambda p: runs(p, "meta_pixel", "FTF"), ["FAIL K06 P2"]),
    ("K06", "cookie deleted by the stop", tier3, aliases("P4", cookie("_gcl_au")), ["FAIL K06 P4"]),
    ("K07", "reject behind settings, no R6", tier2, set_("spec.banner", UNEQUAL), ["FAIL K07"]),
    ("K07", "reject is a link, no R6", tier2, set_("spec.banner", REJECT_LINK), ["FAIL K07"]),
    ("K07", "accept is a link, reject behind settings, no R6", tier2,
     many(set_("spec.banner", copy.deepcopy(UNEQUAL)),
          lambda p: p["spec"]["banner"]["first_screen"][0].update(element="link")), ["FAIL K07"]),
    ("K07", "R6 on an equal banner", tier3, set_("spec.banner", EQUAL), ["FAIL K07 P5"]),
    ("K08", "cookie in no state", tier2, locate("P5", {"sentence": CLAIM, **cookie("_none")}), ["FAIL K08 P5"]),
    ("K09", "cookie in no state", tier2, locate("D3", cookie("_none")), ["FAIL K09 D3"]),
    ("K09", "domain never contacted", tier2, locate("D2", {"domain": "vimeo.com"}), ["FAIL K09 D2"]),
    ("K09", "R7 decoy", tier2, locate("D4", {"sentence": CHAT, **domain("vimeo.com")}), ["FAIL K09 D4"]),
    ("K10", "a domain is missing", tier2, aliases("P1", cookie("_ga_*"), GTM), ["FAIL K10 P1"]),
    ("K10", "a cookie is missing", tier2, aliases("P1", domain("google-analytics.com"), GTM), ["FAIL K10 P1"]),
    ("K10", "R3, one of two domains", tier2, linkedin_for_pebblepath, ["FAIL K10 P3"]),
    ("K10", "R5, domain missing", tier2, aliases("P2"), ["FAIL K10 P2"]),
    ("K10", "domain not shared on this site", tier2, aliases("P1", *GA_REST), ["FAIL K10 P1"]),
    ("K10", "shared, one entry, not listed", tier2,
     many(lambda p: also_doubleclick(p, google_named=True), aliases("P1", *GA_REST)), ["FAIL K10 P1"]),
    ("K10", "shared, two entries, neither lists it", tier3, aliases("P1", *GA_REST), ["FAIL K10 P1"]),
    ("U01", "not in the key", tier2, lambda p: say(p, 7, "The barn is used as we see fit."), ["FAIL U01 section 7"]),
    ("U02", "tracker, no entry", tier2, lambda p: drop(p, "P1"), ["FAIL U02"]),
    ("U02", "a decoy does not count", tier2, lambda p: as_decoy(p, "P1"), ["FAIL U02"]),
    ("U02", "an R5 borderline entry does not count", tier2,
     many(lambda p: drop(p, "P1"), lambda p: add(p, "borderline", borderline("B2", "R5", cookie("_ga")))), ["FAIL U02"]),
    ("U02", "consent-only service", tier2, lambda p: runs(p, "intercom", "TTF", stops=True), ["FAIL U02"]),
    ("U02", "consent-only service, planted R4", tier2,
     many(lambda p: runs(p, "intercom", "TTF", stops=True),
          lambda p: add(p, "issues", issue("P6", "R4", R4_INTERCOM[0], R4_INTERCOM[1:]))), ["FAIL U02"]),
    ("U02", "entry for the shared domain only", tier2,
     many(lambda p: also_doubleclick(p, google_named=True), locate("P1", GTM, [])), ["FAIL U02"]),
    ("U03", "runs after Reject, no entry", tier2, lambda p: drop(p, "P2"), ["FAIL U03"]),
    ("U03", "only a cookie is left", tier3, lambda p: drop(p, "P4"), ["FAIL U03"]),
    ("U03", "a decoy does not count", tier2, lambda p: as_decoy(p, "P2"), ["FAIL U03"]),
    ("U03", "consent-only cookie is left", tier2,
     many(lambda p: runs(p, "intercom", "TTF"), lambda p: add(p, "borderline", borderline("B2", "R4", cookie("intercom-*")))),
     ["FAIL U03"]),
    ("U04", "not named, no entry", tier2, lambda p: swap(p, TWITTER, None), ["FAIL U04"]),
    ("U04", "embed not named", tier3, many(lambda p: swap(p, "Vimeo plays our films.", None),
                                           locate("D5", {"domain": "facebook.net"})), ["FAIL U04"]),
    ("U04", "entry only for the shared domain", tier2,
     many(lambda p: r3_for_google(p, "googletagmanager.com"),
          lambda p: swap(p, "DoubleClick measures our adverts.", None)), ["FAIL U04"]),
    ("U05", "named only in the denial, no R3", tier2,
     many(lambda p: denial(p, "We do not use Twitter here.", cookie("personalization_id")), lambda p: swap(p, TWITTER, None)),
     ["CHECK U05"]),
    ("U05", "named only in the denial, with R3", tier2,
     lambda p: denial(p, "We do not use Pebblepath here.", cookie("_pp_uid")), ["CHECK U05"]),
    ("Q01", "seven planted, tier 2", tier2,
     many(*[lambda p, n=n, e=e: add(p, "issues", issue(f"P{n}", "R1", {"element": e}))
            for n, e in ((6, "retention"), (7, "purposes"))],
          lambda p: add(p, "decoys", decoy("D7", ["R1"], {"element": "user_rights"}))), ["FAIL Q01"]),
    ("Q02", "too few decoys", tier2, lambda p: drop(p, "D5", "D6"), ["FAIL Q02"]),
    ("Q02", "clean site, four decoys", clean, lambda p: drop(p, "D2", "D3", "D4"), ["FAIL Q02"]),
    ("Q03", "none in the first quarter", tier3, many(lambda p: swap(p, EARLY, None), lambda p: say(p, 5, EARLY)), ["FAIL Q03"]),
    ("Q03", "none in the last quarter", tier3, many(lambda p: swap(p, LATE, None), lambda p: say(p, 5, LATE)), ["FAIL Q03"]),
    ("Q05", "five services, tier 3", tier2, set_("log", "demo-02, tier 3, 2026-12-25"), ["FAIL S05", "FAIL Q03", "FAIL Q05"]),
    ("C01", "no reply yet", tier2, set_("reply", None), ["INFO C01"]),
    ("C01", "no block", tier2, set_("reply", lambda r: "I could not do it."), ["FAIL C01 block"]),
    ("C01", "two blocks", tier2, set_("reply", lambda r: f"```json\n{json.dumps(r)}\n```\n" * 2), ["FAIL C01 block"]),
    ("C01", "other rubric", tier2, reply(lambda r: r.update(rubric="# Rubric v0.2")), ["FAIL C01 rubric"]),
    ("C01", "other site", tier2, reply(lambda r: r.update(site_id="demo-03")), ["FAIL C01 site id"]),
    ("C01", "item without a location", tier2, reply(lambda r: r["problems"][2].pop("location")), ["FAIL C01 problem 3"]),
    ("C01", "arguable item of the wrong shape", tier2,
     reply(lambda r: r["arguable"].append(problem("R3", {"cookie": "_ga"}))), ["FAIL C01 arguable 2"]),
    ("C02", "a planted entry is not reported", tier2, reply(lambda r: r["problems"].pop(2)), ["INFO C02 P3"]),
    ("C03", "a problem the key does not have", tier2,
     reply(lambda r: r["problems"].append(problem("R1", {"element": "retention"}))), ["CHECK C03 problem 6"]),
    ("C04", "a decoy, twice, counts once", tier2,
     reply(lambda r: r["problems"].extend([problem("R3", {"domain": "intercom.io"}),
                                           problem("R3", {"domain": "widget.intercom.io"})])), ["CHECK C04 D2"]),
    ("C05", "a planted entry called arguable", tier2,
     reply(lambda r: r["arguable"].append(r["problems"].pop(3))), ["CHECK C05 P4"]),
    ("C06", "an error in the site", tier2, reply(lambda r: r["site_errors"].append("The map is missing.")),
     ["CHECK C06 error 1"]),
]

SILENT = [
    ("S01", "optional fields left out", tier2, lambda p: p["spec"].pop("embeds"), []),
    ("S02", "an abbreviation the splitter knows", tier2, lambda p: say(p, 7, "Ask the desk, e.g. Monday staff, for help."), []),
    ("S03", "one word differs", tier2, lambda p: say(p, 9, "Intercom runs the help window."), []),
    ("S04", "the dummy ID", tier2, None, []),
    ("S05", "exactly the floor, tier 2", lambda: tier2(3750), None, []),
    ("S05", "exactly the floor, tier 3", lambda: tier3(5000), None, []),
    ("S06", "a law", tier2, lambda p: say(p, 3, "This follows section 12 of the Example Act."), []),
    ("S06", "a law, with a subsection", tier2, lambda p: say(p, 3, "Section 12(1)(a) of the Privacy Policy Act applies."), []),
    ("S06", "no number", tier2, lambda p: say(p, 3, "The section on cookies says more."), []),
    ("K01", "a good key", tier2, None, []),
    ("K02", "each sentence there once", tier3, None, []),
    ("K03", "with a listed phrase", tier2, None, []),
    ("K04", "named only in the claim", tier2, lambda p: denial(p, "We do not use Pebblepath here.", cookie("_pp_uid")),
     ["CHECK U05"]),
    ("K04", "shared domain, one of two named", tier2, lambda p: r3_for_google(p, "googletagmanager.com"), []),
    ("K05", "runs before the choice", tier2, None, []),
    ("K06", "cookie the stop cannot delete", tier3, None, []),
    ("K07", "unequal banner with R6", tier3, None, []),
    ("K07", "two buttons of different size", tier2, set_("spec.banner", QUIET), []),
    ("K08", "only after Accept", tier2, locate("P5", {"sentence": CLAIM, **cookie("personalization_id")}), []),
    ("K08", "target aliases are not tested", tier2,
     lambda p: entry(p, "P5")["aliases"].update(target=[cookie("_none")]), []),
    ("K09", "only after Accept; R1 and R6 decoys", tier2, locate("D3", cookie("personalization_id")), []),
    ("K10", "R3, both domains", tier2, lambda p: linkedin_for_pebblepath(p, "linkedin.com"), []),
    ("K10", "shared, the other entry lists it", tier3,
     many(aliases("P1", *GA_REST), aliases("P2", cookie("IDE"), domain("doubleclick.net"), GTM)), []),
    ("K10", "shared, both list it: the loader refuses", tier3,
     aliases("P2", cookie("IDE"), domain("doubleclick.net"), GTM), ["FAIL K01"]),
    ("U01", "a decoy has it", tier2, many(lambda p: say(p, 7, "The barn is used as we see fit."), lambda p: add(
        p, "decoys", decoy("D7", ["R2"], {"sentence": "The barn is used as we see fit."}))), []),
    ("U02", "tracker, borderline R4", tier2,
     many(lambda p: drop(p, "P1"), lambda p: add(p, "borderline", borderline("B2", "R4", cookie("_ga")))), []),
    ("U02", "consent-only service, borderline R4", tier2,
     many(lambda p: runs(p, "intercom", "TTF", stops=True),
          lambda p: add(p, "borderline", borderline("B2", "R4", domain("intercom.io")))), []),
    ("U03", "tracker, borderline R5", tier2,
     many(lambda p: drop(p, "P2"), lambda p: add(p, "borderline", borderline("B2", "R5", cookie("_fbp")))), []),
    ("U03", "an embed", tier3, lambda p: p["spec"]["embeds"][1].update(runs=_runs([True, True, True])), []),
    ("U04", "a decoy covers it", tier2, lambda p: swap(p, INTERCOM, None), []),
    ("U04", "borderline R3 covers it", tier2,
     many(lambda p: swap(p, TWITTER, None),
          lambda p: add(p, "borderline", borderline("B2", "R3", {"domain": "twitter.com"}))), []),
    ("U05", "also named elsewhere", tier2,
     lambda p: denial(p, "We do not use Twitter here.", cookie("personalization_id")), []),
    ("Q01", "clean site", clean, None, []),
    ("Q02", "both ends", tier2, lambda p: drop(p, "D6"), []),
    ("Q03", "tier 2, all in the middle", tier2, None, []),
    ("Q05", "tier 3", tier3, None, []),
    ("C01", "text around it, extra fields", tier2, reply(lambda r: (r.update(note="x"), r["problems"][0].update(sure=True))), []),
    ("C01", "the marks of the block are lost", tier2, set_("reply", lambda r: "json\n" + json.dumps(r, indent=1) + "\nDone."), []),
    ("C01", "other capitals", tier2, reply(lambda r: (r.update(rubric="Rubric v0.3"), r["problems"][0].update(issue_type="r4"),
                                                      r["problems"][0]["location"].update(kind="Cookie"))), []),
    ("C02", "reported through an alias", tier2,
     reply(lambda r: r["problems"][0].update(location=domain("www.google-analytics.com"))), []),
    ("C03", "a borderline entry", tier2, reply(lambda r: r["problems"].append(problem("R2", {"sentence": NEWS}))), []),
    ("C04", "a decoy called arguable", tier2, reply(lambda r: r["arguable"].append(problem("R3", {"domain": "intercom.io"}))), []),
    ("C05", "a borderline entry called arguable", tier2, None, []),
    ("C06", "no errors", tier2, None, []),
]


def _ids(cases):
    return [f"{c[0]}: {c[1]}" for c in cases]


@pytest.mark.parametrize("make", [tier2, tier3, clean])
def test_nothing_fires_on_a_good_package(make, run):
    r = run(make())
    assert r.lines == [] and "nothing found" in r.screen and "not run" not in r.screen
    assert r.exit == 0 and "Nothing to correct." in r.detail


@pytest.mark.parametrize("code, what, make, change, expected", FIRES, ids=_ids(FIRES))
def test_fires(code, what, make, change, expected, run):
    p = make()
    if change:
        change(p)
    r = run(p)
    assert r.lines == expected
    assert any(line.split()[1] == code for line in r.lines)
    assert r.exit == int(any(line.startswith("FAIL") for line in r.lines))


@pytest.mark.parametrize("code, what, make, change, expected", SILENT, ids=_ids(SILENT))
def test_stays_silent(code, what, make, change, expected, run):
    p = make()
    if change:
        change(p)
    r = run(p)
    assert r.lines == expected
    assert all(line.split()[1] != code for line in r.lines)


def test_ranges():
    """Q01, Q02 and Q05 at and just outside every end of their range."""
    def fires(check, tier, planted=5, decoys=5, outside=5):
        key = SimpleNamespace(issues=[0] * planted, decoys=[0] * decoys)
        spec = SimpleNamespace(services=[0] * (outside - 1), embeds=[0])
        return bool(list(check(SimpleNamespace(tier=tier, key=key, spec=spec, clean=not planted))))
    assert [n for n in range(1, 10) if not fires(checker.q01, 2, planted=n)] == [4, 5, 6]
    assert [n for n in range(1, 10) if not fires(checker.q01, 3, planted=n)] == [5, 6, 7]
    assert [n for n in range(1, 14) if not fires(checker.q05, 2, outside=n)] == [4, 5, 6, 7]
    assert [n for n in range(1, 14) if not fires(checker.q05, 3, outside=n)] == [6, 7, 8, 9, 10]
    assert [n for n in range(14) if not fires(checker.q02, 2, planted=4, decoys=n)] == [4, 5, 6]
    assert [n for n in range(14) if not fires(checker.q02, 3, planted=7, decoys=n)] == [7, 8, 9, 10]
    assert [n for n in range(14) if not fires(checker.q02, 3, planted=0, decoys=n)] == [5, 6, 7]


def test_clean_sites_are_counted(run):
    two = run(clean(site_id="demo-01"), clean(site_id="demo-02"), tier2(site_id="demo-03"))
    assert two.lines == [] and "Sites: 3. Clean sites: 2." in two.screen


def test_more_than_two_clean_sites(run):
    r = run(*[clean(site_id=f"demo-0{n}") for n in (1, 2, 3)])
    assert r.lines == ["FAIL Q04"] and r.exit == 1
    assert r.screen.splitlines()[-1] == "FAIL 1, CHECK 0, INFO 0"
    assert not any("Q04" in d for d in r.details)  # about the batch, not one writer's site


@pytest.mark.parametrize("text, owner, named", [
    ("We use X here.", "x_pixel", True), ("An X-ray room is next door.", "x_pixel", False),
    ("Mark the box with an x.", "x_pixel", False), ("The x pixel counts visits.", "x_pixel", True),
    ("Metadata is kept.", "meta_pixel", False), ("A meta study.", "meta_pixel", False), ("Meta's tool.", "meta_pixel", True),
    ("We write for clarity.", "microsoft_clarity", False), ("Clarity records clicks.", "microsoft_clarity", True),
    ("GOOGLE counts.", "youtube_nocookie", True), ("We use facebook.", "meta_pixel", True),
])
def test_naming_words(text, owner, named):
    assert checker._names(text, owner) is named


def test_checks_that_cannot_run_are_named(run):
    p = tier2()
    p["key"] = None
    r = run(p)
    not_run = next(x for x in r.screen.splitlines() if x.startswith("not run")).split()[2:]
    assert {"K02", "K10", "U01", "U05", "Q01", "Q03"} <= set(not_run)
    assert not {"S02", "S06", "Q05"} & set(not_run)


def test_a_spec_fault_does_not_hide_text_faults(run):
    # At most three rounds of corrections: one round should show what it can.
    p = tier2()
    p["spec"].pop("banner")
    say(p, 7, "See section 4 for more.")
    assert run(p).lines == ["FAIL S01 spec", "FAIL S06 section 7"]


# ===================================================== 3. screen and detail file

MARK = "Zanzibar"


def marked_package():
    """Faults of every kind, with a marker word wherever free text is possible."""
    p = tier2(site_id=f"{MARK.lower()}-site")
    say(p, 7, f"{MARK} is here. {MARK} is there.")
    say(p, 7, f"The {MARK} barn is used as we see fit.")
    say(p, 7, f"See section 4 about {MARK}.")
    p["spec"]["notice"]["sections"][6]["heading"] = MARK
    entry(p, "P1").update(id=f"{MARK}1", aliases=[cookie(MARK)])
    entry(p, "D3").update(id=f"{MARK}-decoy", location=cookie(f"{MARK}2"))
    entry(p, "B1").update(id=f"{MARK} b", rule=MARK, location={"sentence": MARK})
    svc(p, "x_pixel")["tracking_id"] = MARK
    swap(p, TWITTER, None)
    reply(lambda r: (r["problems"].append(problem("R1", {"element": "retention"}, reason=MARK)),
                     r["site_errors"].append(MARK)))(p)
    return p


def test_nothing_from_the_package_reaches_the_screen(run):
    r = run(marked_package())
    assert MARK.lower() not in r.screen.lower()
    assert {"FAIL K05 issue 1", "FAIL K09 decoy 3", "FAIL K02 borderline 1"} <= set(r.lines)
    assert "folder 1" in r.screen
    assert r.detail.count(MARK) > 8  # the writer does see it


@pytest.mark.parametrize("part", ["spec", "key", "log", "reply"])
def test_broken_files_leak_nothing(part, run):
    p = tier2()
    p[part] = {"key": {"site_id": MARK, MARK: MARK}, "reply": lambda r: MARK}.get(part, MARK)
    r = run(p)
    assert r.exit == 1 and MARK not in r.screen


def test_a_crash_shows_only_its_type_and_place(run, monkeypatch):
    def broken(site):
        raise RuntimeError(f"{MARK} {site.folder}")
    monkeypatch.setattr(checker, "CHECKS", [(broken, "text")])
    p = tier2()
    old = "FAIL S01 | an old line"
    monkeypatch.setattr(checker, "check_site", lambda f, b, real=checker.check_site: (
        (f / f"{f.name}-checker.txt").write_text(old, encoding="utf-8"), real(f, b))[1])
    r = run(p)
    assert r.exit == 2 and re.search(r"SCRIPT ERROR RuntimeError at check\.py:\d+", r.screen)
    assert MARK not in r.screen + r.detail and old not in r.detail


def test_detail_file(run):
    p = tier2()
    drop(p, "P1")
    add(p, "issues", issue("P6", "R1", {"element": "retention"}))
    reply(lambda r: (r["problems"].pop(), r["problems"].append(problem("R3", {"domain": "intercom.io"}, reason="Not clear to me.")),
                     r["site_errors"].append("The map is missing.")))(p)
    r = run(p)
    assert r.lines == ["FAIL U02", "INFO C02 P6", "CHECK C04 D2", "CHECK C06 error 1"]
    lines = r.detail.splitlines()[2:]
    assert [x.split(" | ")[0] for x in lines] == ["FAIL U02", "CHECK C04 D2", "CHECK C06 error 1"]  # C02 is for Nick only
    assert "google_analytics" in lines[0] and lines[0].endswith(checker.FIX["U02"])
    assert "intercom.io" in lines[1] and "Not clear to me." in lines[1]
    assert "The map is missing." in lines[2]


def test_unusable_reply_is_not_mentioned_to_the_writer(run):
    p = tier2()
    p["reply"] = lambda r: "nothing"
    r = run(p)
    assert r.lines == ["FAIL C01 block"] and "C01" not in r.detail and "Nothing to correct." in r.detail


def test_every_code_has_an_instruction_and_both_kinds_of_case():
    codes = {name.upper() for name in vars(checker) if re.fullmatch(r"[skuqb]\d\d", name)}
    codes |= {"S01", "K01"} | {f"C0{n}" for n in range(1, 7)}
    assert codes - checker.NICK_ONLY == set(checker.FIX)
    tested_apart = {"B01"}  # with a bundle, below; Q04 is about the batch, above
    assert {c[0] for c in FIRES} == {c[0] for c in SILENT} == codes - tested_apart
    for text in checker.FIX.values():  # nothing about the project or its arms
        assert not re.search(r"\b(arms?|agents?|scor\w+|iceberg|nick|research|tests?)\b", text, re.I), text


def test_only_the_detail_file_is_written(tmp_path, capsys):
    p = marked_package()
    folder = write(tmp_path / "packages", p)
    prints = lambda: {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in folder.iterdir()}
    before = prints()
    checker.main([str(tmp_path / "packages")])
    first = prints()
    new = f"{p['id']}-checker.txt"
    assert set(first) - set(before) == {new} and {k: v for k, v in first.items() if k != new} == before
    # A second run replaces it, also when there is nothing left to say.
    (folder / new).write_text("old", encoding="utf-8")
    checker.main([str(tmp_path / "packages")])
    assert prints() == first
    assert [x.name for x in (tmp_path / "packages").iterdir()] == [p["id"]]
    capsys.readouterr()


@pytest.mark.parametrize("make, words", [
    (lambda t: t / "missing", "not found"),
    (lambda t: t, "holds no site folders"),
    (lambda t: write(t, tier2()), "folder of one site"),
    (lambda t: REPO / "data" / "synthetic", "outside the project"),
    (lambda t: REPO.parent, "outside the project"),
])
def test_wrong_folders_are_refused(make, words, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(checker, "check_site", lambda *a: pytest.fail("must not read anything"))
    assert checker.main([str(make(tmp_path))]) == 2
    out = capsys.readouterr().out
    assert words in out and str(tmp_path) not in out and str(REPO) not in out


def test_no_private_path_in_the_code():
    for f in (REPO / "src" / "checker").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"[A-Z]:[\\/]|private[\\/]|Users", text), f.name


# ===================================================== 4. the later check (B01)

def made_up_bundle(p):
    """A bundle as the site should give it, from the prediction."""
    states = predict(Spec.model_validate(p["spec"]))
    sentences = [s for sec in p["spec"]["notice"]["sections"] for b in sec["blocks"] for s in b.get("p", b.get("ul"))]
    return {"notice": {"blocks": [{"type": "paragraph", "sentences": [{"id": "S1", "text": s} for s in sentences]}]},
            "banner": {"present": True},
            "states": {n: {"cookies": [{"name": c} for c in sorted(set().union(*s.cookies.values()))],
                           "third_parties": [{"host": h} for h in sorted(set().union(*s.hosts.values()))]}
                       for n, s in states.items()}}


def _without(bundle, state, name):
    s = bundle["states"][state]
    s["cookies"] = [c for c in s["cookies"] if not c["name"].startswith(name)]
    s["third_parties"] = [h for h in s["third_parties"] if name not in h["host"]]


@pytest.mark.parametrize("change, expected", [
    (lambda b: None, []),
    (lambda b: _without(b, "before_choice", "_ga"), []),  # its domains are still there
    (lambda b: b["states"].update(before_choice={"cookies": [], "third_parties": []}), ["FAIL B01 P1"]),
    (lambda b: b["states"].update(after_reject={"cookies": [], "third_parties": []}), ["FAIL B01 P2"]),
    (lambda b: b["notice"]["blocks"][0].update(sentences=[
        s for s in b["notice"]["blocks"][0]["sentences"] if s["text"] != OPEN]), ["FAIL B01 P4"]),
    (lambda b: b["banner"].update(present=False), ["FAIL B01 D5"]),
    (lambda b: [_without(b, s, "demo_session") for s in b["states"]], ["FAIL B01 D3"]),
])
def test_key_entries_against_a_bundle(change, expected, run):
    p = tier2()
    p["bundle"] = made_up_bundle(p)
    change(p["bundle"])
    assert run(p).lines == expected


def test_a_site_without_a_bundle_is_not_passed(run, tmp_path):
    (tmp_path / "empty").mkdir()
    r = run(tier2(), bundles=tmp_path / "empty")
    assert r.lines == [] and "not run: B01" in r.screen and "nothing found" not in r.screen


@pytest.mark.parametrize("make", [tier2, tier3])
def test_a_package_built_and_captured_for_real(make, run, tmp_path):
    p = make()
    spec = Spec.model_validate(p["spec"])
    record = capture_site(p["id"], *build(spec, tmp_path / "built"))
    assert record["valid"], record["problems"]
    p["bundle"] = build_bundle(record, record["banner"]["screenshot_png"], load_reference())
    r = run(p)
    assert r.lines == [] and "nothing found" in r.screen
