"""What a site does in each consent state, worked out from its spec alone.

The site is not built or captured here. The rules are those of the site
builder (src/generator/build.py) and the capture (src/capture/capture.py):

- each state is a fresh visit that starts on the home page, no choice stored;
- a click stores the choice, stops what the spec says it stops, and loads what
  runs in the new state, unless it is loaded already;
- the visit then opens the privacy page: services that run in that state load
  again there, embeds do not, because they sit only on the home page;
- after a click, only requests made after it count, but every cookie the
  browser still holds at the end counts.

tests/test_checker.py compares the result with real offline captures.
"""
import re
from dataclasses import dataclass, field

from src.generator.catalogue import CATALOGUE

STATES = ("before_choice", "after_reject", "after_accept")
SITE = "the site itself"  # owner of the site's own cookies

# Hosts and cookies of each service and embed. The tests keep this equal to the
# table in tests/test_vendors.py, which is checked against a real capture.
FACTS = {
    "google_analytics": (("www.googletagmanager.com", "www.google-analytics.com"), ("_ga", "_ga_TEST-ICEBERG")),
    "doubleclick": (("www.googletagmanager.com", "ad.doubleclick.net"), ("_gcl_au", "IDE")),
    "meta_pixel": (("connect.facebook.net",), ("_fbp",)),
    "intercom": (("widget.intercom.io", "api-iam.intercom.io"),
                 ("intercom-id-iceberg0", "intercom-session-iceberg0", "intercom-device-id-iceberg0")),
    "linkedin_insight": (("snap.licdn.com", "px.ads.linkedin.com"), ("li_fat_id", "bcookie")),
    "microsoft_clarity": (("www.clarity.ms",), ("_clck", "_clsk")),
    "hotjar": (("static.hotjar.com", "script.hotjar.com"), ("_hjSessionUser_0000000", "_hjSession_0000000")),
    "x_pixel": (("static.ads-twitter.com", "analytics.twitter.com"), ("personalization_id",)),
    "pinterest_tag": (("s.pinimg.com", "ct.pinterest.com"), ("_pin_unauth", "_pinterest_ct_ua")),
    "tallyfox_analytics": (("collect.tallyfox-analytics.com",), ()),
    "pebblepath_insights": (("track.pebblepath-insights.com",), ("_pp_uid",)),
    "openstreetmap": (("www.openstreetmap.org",), ()),
    "vimeo": (("player.vimeo.com",), ("vuid",)),
    "youtube_nocookie": (("www.youtube-nocookie.com",), ()),
}
# Hosts asked when a service runs without cookies (cookies "none" in the spec).
NO_COOKIE_HOSTS = {
    "google_analytics": ("www.googletagmanager.com", "www.google-analytics.com"),
    "doubleclick": ("www.googletagmanager.com", "pagead2.googlesyndication.com"),
    "microsoft_clarity": ("www.clarity.ms",),
}


@dataclass
class State:
    """Requests and cookies that count as evidence in one state, per owner (a
    service or embed key, or SITE)."""
    hosts: dict = field(default_factory=dict)
    cookies: dict = field(default_factory=dict)


def stop_deletes(js: str) -> list[str]:
    """Cookie names a stop function deletes; "name*" where it tests a prefix."""
    names = re.findall(r"document\.cookie = '([^=']+)=", js)
    names += re.findall(r"name === '([^']+)'", js)
    names += [p + "*" for p in re.findall(r"name\.indexOf\('([^']+)'\) === 0", js)]
    return sorted(set(names))


def _deleted(name: str, patterns: list[str]) -> bool:
    return any(name.startswith(p[:-1]) if p.endswith("*") else name == p for p in patterns)


def _cookie_free(service, moment: str) -> bool:
    mode = service.cookies if isinstance(service.cookies, str) else getattr(service.cookies, moment)
    return mode == "none"


def _visit(spec, state: str) -> State:
    before, after = State(), State()
    jar = {SITE: {c.name for c in spec.first_party_cookies}}

    def load(owner, seen, cookie_free=False):
        hosts, cookies = (NO_COOKIE_HOSTS[owner], ()) if cookie_free else FACTS[owner]
        seen.hosts.setdefault(owner, set()).update(hosts)
        jar.setdefault(owner, set()).update(cookies)

    # Home page, before any choice.
    for s in spec.services:
        if s.runs.no_choice:
            load(s.service, before, _cookie_free(s, "no_choice"))
    for e in spec.embeds:
        if e.runs.no_choice:
            load(e.embed, before)
    seen = before

    if state != "before_choice":
        seen = after
        jar[SITE].add(spec.choice_cookie.name)
        for s in spec.services:
            if state == "after_reject" and s.runs.no_choice and s.on_reject_click != "keeps_running":
                gone = stop_deletes(CATALOGUE[s.service].stop_js)
                jar[s.service] = {c for c in jar[s.service] if not _deleted(c, gone)}
            # At the click and again on the privacy page, or, if it was loaded
            # already, on the privacy page only: the same hosts and cookies.
            if getattr(s.runs, state):
                load(s.service, after, _cookie_free(s, state))
        for e in spec.embeds:
            if getattr(e.runs, state) and not e.runs.no_choice:
                load(e.embed, after)

    seen.cookies = {owner: names for owner, names in jar.items() if names}
    return seen


def predict(spec) -> dict[str, State]:
    """{state: State} for a valid spec (src/generator/spec.py)."""
    return {state: _visit(spec, state) for state in STATES}
