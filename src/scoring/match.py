"""Location matching (plan: "Scoring" and "Finding schema", matching rules).

Strict matching: the issue type must be equal (checked by the caller), then
the location is compared here, per location type:

  R1      the same element
  R2      sentences at 90% similarity or more, after normalising
  R3      domains, shortened to their registrable domain
  R4, R5  the same kind; cookies by exact name (a `*` in the key's name is a
          wildcard), domains shortened
  R6      always (the location is always consent_banner)
  R7      both parts: the sentence (90% rule) and the cookie or domain

Decisions of 14 December: similarity is difflib's ratio on normalised text;
domains are shortened by their last two labels, or three where the last two
are a known two-part suffix (no package, no network).
"""
import fnmatch
import re
from difflib import SequenceMatcher
from urllib.parse import urlsplit

SIMILARITY = 0.90

# Two-part public suffixes under which the registrable domain has three
# labels. Enough for the synthetic sites; to be revisited before municipal
# sampling (Canadian provincial suffixes such as on.ca are already here).
TWO_PART_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "ltd.uk", "plc.uk", "me.uk",
    "com.au", "net.au", "org.au", "gov.au", "edu.au",
    "co.nz", "org.nz", "govt.nz",
    "co.jp", "ne.jp", "or.jp",
    "com.br", "com.mx", "co.za", "co.in", "com.cn",
    "ab.ca", "bc.ca", "mb.ca", "nb.ca", "nf.ca", "nl.ca", "ns.ca", "nt.ca",
    "nu.ca", "on.ca", "pe.ca", "qc.ca", "sk.ca", "yk.ca", "gc.ca",
}

def shorten_domain(name: str) -> str:
    """'https://www.google-analytics.com/g/collect' -> 'google-analytics.com'.
    Scheme, port, path and a trailing dot are dropped; IP addresses are kept."""
    name = name.strip().lower()
    host = (urlsplit(name if "//" in name else "//" + name).hostname or name).rstrip(".")
    labels = host.split(".")
    if ":" in host or re.fullmatch(r"[0-9.]+", host) or len(labels) <= 2:
        return host
    keep = 3 if ".".join(labels[-2:]) in TWO_PART_SUFFIXES else 2
    return ".".join(labels[-keep:])


def normalise_sentence(text: str) -> str:
    """Ignore case, spacing and punctuation."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def sentence_similarity(a: str, b: str) -> float:
    # autojunk=False: by default difflib ignores common characters once a text
    # reaches 200 characters, which made near-exact quotes of long sentences
    # score far below 90% (runs/reports/autojunk-check.md, 15 December).
    return SequenceMatcher(None, normalise_sentence(a), normalise_sentence(b), autojunk=False).ratio()


def sentences_match(a: str, b: str) -> bool:
    return sentence_similarity(a, b) >= SIMILARITY


def _cookie_or_domain(key_kind, key_name, kind, name) -> bool:
    if key_kind != kind:
        return False
    if kind == "cookie":
        # Exact, case included: browsers treat _GA and _ga as different cookies.
        return fnmatch.fnmatchcase(name, key_name) if "*" in key_name else name == key_name
    return shorten_domain(name) == shorten_domain(key_name)


def location_matches(issue_type: str, key_loc, loc) -> bool:
    """Does a finding's location match one key location (primary or alias)?
    Both have the finding-schema shape for issue_type. R7 is handled by
    r7_matches, because its aliases are given per part."""
    if issue_type == "R1":
        return key_loc["element"] == loc["element"]
    if issue_type == "R2":
        return sentences_match(key_loc["sentence"], loc["sentence"])
    if issue_type == "R3":
        return shorten_domain(key_loc["domain"]) == shorten_domain(loc["domain"])
    if issue_type in ("R4", "R5"):
        return _cookie_or_domain(key_loc["kind"], key_loc["name"], loc["kind"], loc["name"])
    if issue_type == "R6":
        return True
    if issue_type == "R7":
        return (sentences_match(key_loc["sentence"], loc["sentence"])
                and _cookie_or_domain(key_loc["kind"], key_loc["name"], loc["kind"], loc["name"]))
    raise ValueError(f"unknown issue type {issue_type!r}")


def r7_matches(primary: dict, sentence_aliases: list, target_aliases: list, loc: dict) -> bool:
    sentences = [primary["sentence"]] + [a["sentence"] for a in sentence_aliases]
    targets = [(primary["kind"], primary["name"])] + [(a["kind"], a["name"]) for a in target_aliases]
    return (any(sentences_match(s, loc["sentence"]) for s in sentences)
            and any(_cookie_or_domain(k, n, loc["kind"], loc["name"]) for k, n in targets))
