"""Vendor stand-ins: every service and embed the generator offers is answered
offline, sets the cookies its vendor documents (and no others), uses invalid
IDs only, and changes nothing for the dev sites.

Two made-up sites are built here, in a temporary folder (never in
data/synthetic/): one that loads every vendor, and one that loads the
vendors that can run without cookies in that mode.
"""
import copy
import hashlib
import json
import re

import pytest
from pydantic import ValidationError

from src.bundle.bundle import NO_DESCRIPTION, describe_cookie, describe_host
from src.capture.capture import SYNTHETIC, capture_site
from src.generator.build import build
from src.generator.catalogue import CATALOGUE, EMBEDS
from src.generator.spec import Spec
from tests.test_generator import HINT_WORDS

STUBS_DIR = SYNTHETIC / "stubs"
STUBS = json.loads((STUBS_DIR / "stubs.json").read_text(encoding="utf-8"))
RAW = json.loads((SYNTHETIC / "specs" / "dev-01.json").read_text(encoding="utf-8"))
REFERENCE = json.loads((SYNTHETIC.parent / "reference" / "reference.json").read_text(encoding="utf-8"))
# Reference entries that existed before the vendor stand-ins.
OLD_ENTRIES = {"_ga", "_ga_*", "_fbp", "PHPSESSID", "csrftoken",
               "google-analytics.com", "googletagmanager.com", "connect.facebook.net", "openstreetmap.org"}
FIRST = "127.0.0.1"  # domain of the site's own (first-party) cookies
BROWSER_MAX_DAYS = 400  # Chromium's cap on any cookie lifetime

# What each vendor's stand-in must do, from the vendor's own pages
# (runs/reports/vendor-standins.md). Cookies: (name, domain, lifetime in days).
VENDORS = {
    "google_analytics": {"hosts": {"www.googletagmanager.com", "www.google-analytics.com"},
                         "cookies": {("_ga", FIRST, 730), ("_ga_TEST-ICEBERG", FIRST, 730)}},
    "meta_pixel": {"hosts": {"connect.facebook.net"}, "cookies": {("_fbp", FIRST, 90)}},
    "doubleclick": {"hosts": {"www.googletagmanager.com", "ad.doubleclick.net"},
                    "cookies": {("_gcl_au", FIRST, 90), ("IDE", ".doubleclick.net", 730)}},
    "intercom": {"hosts": {"widget.intercom.io", "api-iam.intercom.io"},
                 "cookies": {("intercom-id-iceberg0", FIRST, 270), ("intercom-session-iceberg0", FIRST, 7),
                             ("intercom-device-id-iceberg0", FIRST, 270)}},
    "linkedin_insight": {"hosts": {"snap.licdn.com", "px.ads.linkedin.com"},
                         "cookies": {("li_fat_id", FIRST, 30), ("bcookie", ".linkedin.com", 365)}},
    "microsoft_clarity": {"hosts": {"www.clarity.ms"},
                          # CLID (third party) is documented but not modelled: the stand-ins
                          # answer per host, and the script and the cookie-free collect
                          # request share www.clarity.ms (summary: "Documented but not modelled").
                          "cookies": {("_clck", FIRST, 365), ("_clsk", FIRST, 1)}},
    # Hotjar: static.hotjar.com is not documented (Nick's page text, 14 Dec).
    "hotjar": {"hosts": {"static.hotjar.com", "script.hotjar.com"},
               "cookies": {("_hjSessionUser_0000000", FIRST, 365), ("_hjSession_0000000", FIRST, 1 / 48)}},
    # X: lifetime of personalization_id not documented; 365 days chosen.
    "x_pixel": {"hosts": {"static.ads-twitter.com", "analytics.twitter.com"},
                "cookies": {("personalization_id", ".twitter.com", 365)}},
    # Pinterest: lifetimes and the third-party domain not documented; chosen.
    "pinterest_tag": {"hosts": {"s.pinimg.com", "ct.pinterest.com"},
                      "cookies": {("_pin_unauth", FIRST, 365), ("_pinterest_ct_ua", ".pinterest.com", 365)}},
    # Tallyfox Analytics: an invented vendor (dev-11 build sheet); script and
    # collection request on one host, no cookies, no storage.
    "tallyfox_analytics": {"hosts": {"collect.tallyfox-analytics.com"}, "cookies": set()},
    # Pebblepath Insights: an invented vendor (dev-14 build sheet); script and
    # beacon on one host, one first-party cookie for 400 days, no storage.
    "pebblepath_insights": {"hosts": {"track.pebblepath-insights.com"}, "cookies": {("_pp_uid", FIRST, 400)}},
    "openstreetmap": {"hosts": {"www.openstreetmap.org"}, "cookies": set()},
    "vimeo": {"hosts": {"player.vimeo.com"}, "cookies": {("vuid", "player.vimeo.com", 730)}},
    "youtube_nocookie": {"hosts": {"www.youtube-nocookie.com"}, "cookies": set()},
}
# Invented vendors: no real company, so nothing true to quote in the reference
# list. They are left out of the reference check, and must have no entry
# (Nick, 18 Dec: dev-11 question 6; Pebblepath: dev-14 build sheet).
INVENTED = {"tallyfox_analytics", "pebblepath_insights"}
# With cookies "none": the hosts still asked, and no cookie at all.
NO_COOKIE_HOSTS = {
    "google_analytics": {"www.googletagmanager.com", "www.google-analytics.com"},
    "doubleclick": {"www.googletagmanager.com", "pagead2.googlesyndication.com"},
    "microsoft_clarity": {"www.clarity.ms"},
}
# Hashes of the generated dev-01 and dev-02 files, taken before the vendor
# stand-ins were added: the dev sites must come out byte for byte the same.
DEV_HASHES = {
    "dev-01/clickpath.json": "c55dda09b41c63f3126aac315f67582791b38adcc43ed88cdc095fd7b6d7868b",
    "dev-01/site/index.html": "737c1055ddbae13b23be571810c7f6e065adab39a733659bc780f542b2f66746",
    "dev-01/site/js/consent.js": "6add84a4649ace1c0c8609029b52da56a9b0c457d6f5bd9852e9f591b14c58da",
    "dev-01/site/js/services.js": "d680ee5c5d7a3c288c5c978d9e498603a04df94ab0af22134a5975fec6f3c108",
    "dev-01/site/js/site.js": "874f8ace597e0d88e4736e60e78088570e838059374826c5d4c1bff6bd3e2852",
    "dev-01/site/privacy.html": "d513f48d64f0d1aacc45aaf18b29904ba151232fc226f5e60bb4393f2849575c",
    "dev-01/site/style.css": "3472ce7f05eadd34a7845004d806bfb7bd5923dbcecf36f828af642d898e6cda",
    "dev-02/clickpath.json": "daf4979bf86b249484de23a50e228461c3018ff527ed0fc8f2a4011c5e346b80",
    "dev-02/site/index.html": "01656d9fc3f7896b1d065505684f4d3b41649281d4add09b233957a25a78adec",
    "dev-02/site/js/consent.js": "f8d523f24c2c1d71a2ca21d192ee9ddc71c593456ba8f1c319e29eb2cdfc04bd",
    "dev-02/site/js/services.js": "ae8a0467a4b56e7707fb2d35e7277f079417a2df52741babdcbd64de26285d7f",
    "dev-02/site/js/site.js": "2342979cc402e4ff9dd5ababa0602ba231c529dfc740bcbeb56cfd50c11e1de2",
    "dev-02/site/privacy.html": "b020a01269b2053d81c9f15815f034d90beef658e7c8a6afd440ee3a2862c0d1",
    "dev-02/site/style.css": "3472ce7f05eadd34a7845004d806bfb7bd5923dbcecf36f828af642d898e6cda",
}


def all_vendors_spec(cookies="set", services=None, embeds=True):
    raw = copy.deepcopy(RAW)
    raw["site_id"] = "vendors"
    raw["first_party_cookies"] = []  # only vendor cookies, plus the choice cookie
    keys = services or sorted(CATALOGUE)
    raw["services"] = [
        {"service": k, "tracking_id": CATALOGUE[k].invalid_ids[0],
         "runs": {"no_choice": True, "after_accept": True, "after_reject": True},
         **({"cookies": cookies} if cookies != "set" else {})}
        for k in keys
    ]
    raw["embeds"] = []
    if embeds:
        for n, k in enumerate(sorted(EMBEDS)):
            e = {"id": f"e{n}", "embed": k, "title": "Video" if k != "openstreetmap" else "Map",
                 "width": 400, "height": 300,
                 "runs": {"no_choice": True, "after_accept": True, "after_reject": True}}
            if "{bbox}" in EMBEDS[k].src:
                e["bbox"] = "-86.5060,47.7970,-86.4940,47.8030"
            raw["embeds"].append(e)
            raw["home"]["sections"][0]["blocks"].append({"embed": f"e{n}"})
    return Spec.model_validate(raw)


@pytest.fixture(scope="module")
def vendors_capture(tmp_path_factory):
    site, cp = build(all_vendors_spec(), tmp_path_factory.mktemp("gen") / "vendors")
    return capture_site("vendors", site, cp)


@pytest.fixture(scope="module")
def no_cookie_capture(tmp_path_factory):
    spec = all_vendors_spec("none", sorted(NO_COOKIE_HOSTS), embeds=False)
    site, cp = build(spec, tmp_path_factory.mktemp("gen") / "nocookie")
    return capture_site("nocookie", site, cp)


def first_state(record):
    return next(s for s in record["states"] if s["state"] == "before_choice")


# 1. Catalogue, stubs and reference agree.

def test_every_vendor_is_offered_and_answered():
    assert set(VENDORS) == set(CATALOGUE) | set(EMBEDS)
    for key, facts in VENDORS.items():
        for host in facts["hosts"]:
            assert host in STUBS, f"{key}: no stand-in answers {host}"
    for entry in STUBS.values():
        assert (STUBS_DIR / entry["file"]).is_file(), entry["file"]


def test_every_vendor_cookie_and_host_is_described():
    for key, facts in VENDORS.items():
        if key in INVENTED:
            continue  # checked the other way round below
        for host in facts["hosts"]:
            assert describe_host(host, REFERENCE) != NO_DESCRIPTION, f"{key}: no reference entry for {host}"
        for name, _, _ in facts["cookies"]:
            assert describe_cookie(name, REFERENCE) != NO_DESCRIPTION, f"{key}: no reference entry for cookie {name}"


def test_invented_vendors_have_no_reference_entry():
    assert INVENTED <= set(VENDORS)
    for key in INVENTED:
        for host in VENDORS[key]["hosts"]:
            assert describe_host(host, REFERENCE) == NO_DESCRIPTION, f"{key}: reference entry for {host}"
        for name, _, _ in VENDORS[key]["cookies"]:
            assert describe_cookie(name, REFERENCE) == NO_DESCRIPTION, f"{key}: reference entry for cookie {name}"


def test_new_reference_entries_say_when_they_were_read():
    for e in REFERENCE["cookies"] + REFERENCE["domains"]:
        if e["match"] not in OLD_ENTRIES:
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", e.get("accessed", "")), e["match"]


# 2. Invalid IDs only.

@pytest.mark.parametrize("key", sorted(CATALOGUE))
def test_listed_ids_have_the_right_shape(key):
    for i in CATALOGUE[key].invalid_ids:
        CATALOGUE[key].check_id(i)


@pytest.mark.parametrize("key, real_looking", [
    ("doubleclick", "DC-1234567"), ("intercom", "abcd1234"),
    ("linkedin_insight", "1234567"), ("microsoft_clarity", "abcdefghij"),
    ("hotjar", "1234567"), ("x_pixel", "o1abc"), ("pinterest_tag", "2612345678901"),
    ("tallyfox_analytics", "tf-1234567"), ("pebblepath_insights", "pp-1234567"),
])
def test_other_ids_are_refused(key, real_looking):
    with pytest.raises(ValueError, match="not one of the known invalid IDs"):
        CATALOGUE[key].check_id(real_looking)


# 3. No outside request goes unanswered.

def test_every_address_in_site_code_has_a_stand_in():
    code = " ".join([e.load_js + e.stop_js + (e.load_js_none or "") for e in CATALOGUE.values()]
                    + [e.src for e in EMBEDS.values()]
                    + [p.read_text(encoding="utf-8") for p in STUBS_DIR.iterdir() if p.suffix in (".js", ".html")])
    hosts = set(re.findall(r"https://([a-z0-9.-]+)", code))
    assert hosts and hosts <= set(STUBS), sorted(hosts - set(STUBS))


def test_all_vendors_site_is_valid(vendors_capture):
    assert vendors_capture["valid"], vendors_capture["problems"]


# 4. Each vendor: its hosts, its cookies with their lifetimes, nothing else.

def test_hosts_asked(vendors_capture):
    asked = {r["host"] for r in first_state(vendors_capture)["requests"]}
    assert asked == set().union(*(f["hosts"] for f in VENDORS.values()))


def test_cookies_set(vendors_capture):
    cookies = [c for c in first_state(vendors_capture)["cookies"] if c["name"] != RAW["choice_cookie"]["name"]]
    seen = {(c["name"], c["domain"]): c["expires_in_days"] for c in cookies}
    wanted = {(n, d): days for f in VENDORS.values() for n, d, days in f["cookies"]}
    assert set(seen) == set(wanted)
    for k, days in wanted.items():
        # Chromium keeps no cookie longer than 400 days, whatever the site asks.
        recorded = min(days, BROWSER_MAX_DAYS)
        assert abs(seen[k] - recorded) <= 1, f"{k}: {seen[k]} days, documented {days} (browser keeps {recorded})"


def test_vendors_without_cookies_set_none(vendors_capture):
    domains = {c["domain"].lstrip(".") for c in first_state(vendors_capture)["cookies"]}
    for key in ("openstreetmap", "youtube_nocookie", "tallyfox_analytics"):
        for host in VENDORS[key]["hosts"]:
            assert not any(host.endswith(d) or d.endswith(host) for d in domains), key


# 5. Requests only, no cookies, where the vendor documents a switch.

def test_no_cookie_mode_sends_requests_but_sets_no_cookies(no_cookie_capture):
    state = first_state(no_cookie_capture)
    assert no_cookie_capture["valid"], no_cookie_capture["problems"]
    assert state["cookies"] == []
    assert {r["host"] for r in state["requests"]} == set().union(*NO_COOKIE_HOSTS.values())


@pytest.mark.parametrize("key", sorted(set(CATALOGUE) - set(NO_COOKIE_HOSTS)))
def test_no_cookie_mode_refused_without_a_documented_switch(key):
    with pytest.raises(ValidationError, match="documents no way to run without cookies"):
        all_vendors_spec("none", [key], embeds=False)


def test_no_cookie_switches_are_exactly_the_documented_ones():
    assert {k for k, e in CATALOGUE.items() if e.load_js_none} == set(NO_COOKIE_HOSTS)


# 6. The dev sites do not change.

@pytest.mark.parametrize("site", ["dev-01", "dev-02"])
def test_dev_sites_build_byte_for_byte_as_before(site, tmp_path):
    from src.generator.spec import load
    site_dir, cp = build(load(SYNTHETIC / "specs" / f"{site}.json"), tmp_path / site)
    base = cp.parent
    got = {f"{site}/{p.relative_to(base).as_posix()}": hashlib.sha256(p.read_bytes()).hexdigest()
           for p in sorted(base.rglob("*")) if p.is_file()}
    assert got == {k: v for k, v in DEV_HASHES.items() if k.startswith(site + "/")}


def test_dev_evidence_is_described_as_before():
    """No new reference entry describes a cookie or host the dev sites show."""
    old = [e for e in REFERENCE["cookies"] + REFERENCE["domains"] if e["match"] in OLD_ENTRIES]
    old = [{k: e[k] for k in ("run_by", "service", "says", "sources")} for e in old]
    for site in ("dev-01", "dev-02"):
        facts = json.loads((SYNTHETIC / "expected" / f"{site}.json").read_text(encoding="utf-8"))
        for state in facts["states"].values():
            for d in [describe_cookie(n, REFERENCE) for n in state["cookies"]] + \
                     [describe_host(h, REFERENCE) for h in state["hosts"]]:
                assert d == NO_DESCRIPTION or d in old, d


# 7. No hints in what a site or the browser receives.

def test_no_hints_in_stubs_or_catalogue():
    texts = [p.read_text(encoding="utf-8") for p in STUBS_DIR.iterdir() if p.is_file()]
    texts += [e.load_js + e.stop_js + (e.load_js_none or "") for e in CATALOGUE.values()]
    texts += [e.src for e in EMBEDS.values()]
    for t in texts:
        for w in HINT_WORDS:
            assert not re.search(w, t, re.IGNORECASE), (w, t[:80])
