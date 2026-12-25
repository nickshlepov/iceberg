"""The baseline's rules R4, R5 and R6 (plan/baseline-spec-v1.md, sections 4 to 6).

Pure functions of the bundle and the table: no file, network or clock. Only
these bundle fields are read: cookie names and request hosts in the
before-choice and after-Reject states, and the banner's controls (type and
label). Decisions of 18 December are marked (2A, 3A, 4A, 5A).
"""
from src.baseline.table import Table

# Copied exactly from the rubric's R6 word lists (the same in v0.1, v0.2 and v0.3), never extended.
# tests/test_baseline.py parses them out of the rubric and compares.
ACCEPT = ["Accept", "Accept all", "Allow all", "Agree", "I agree", "OK",
          "Got it", "Accepter", "Tout accepter", "J'accepte"]
REJECT = ["Reject", "Reject all", "Decline", "Refuse", "Deny",
          "Only necessary", "Necessary only", "Continue without accepting", "Refuser",
          "Tout refuser", "Continuer sans accepter"]

CONFIDENCE = 0.9  # 5A: the arm prompt's value for "directly visible in the evidence"


def _finding(issue_type, location, evidence, explanation):
    return {"issue_type": issue_type, "location": location, "evidence": evidence,
            "statement_kind": "observation", "confidence": CONFIDENCE, "explanation": explanation}


def _by_vendor(state: dict, table: Table) -> list:
    """(vendor, sorted cookie names, sorted hosts) for each table vendor with
    an item in this state, in table order. Unknown items are left out: they
    are never a finding (spec 3)."""
    found = {}
    for c in state.get("cookies", []):
        v = table.vendor_of_cookie(c["name"])
        if v:
            found.setdefault(v.number, (v, set(), set()))[1].add(c["name"])
    for t in state.get("third_parties", []):
        v = table.vendor_of_host(t["host"])
        if v:
            found.setdefault(v.number, (v, set(), set()))[2].add(t["host"])
    return [(v, sorted(cookies), sorted(hosts)) for v, cookies, hosts in (found[n] for n in sorted(found))]


def _per_vendor(issue_type: str, state_name: str, words: str, bundle: dict, table: Table) -> list:
    """One finding per vendor (spec 4 and 5). Location: the vendor's cookie if
    it has one in this same state, else its host; the first in sorted order (2A)."""
    findings = []
    for v, cookies, hosts in _by_vendor(bundle["states"][state_name], table):
        location = {"kind": "cookie", "name": cookies[0]} if cookies else {"kind": "domain", "name": hosts[0]}
        evidence = [f"{state_name}#cookie:{c}" for c in cookies] + [f"{state_name}#host:{h}" for h in hosts]
        n = len(cookies) + len(hosts)
        findings.append(_finding(issue_type, location, evidence,
                                 f"Table vendor {v.name}: {n} item{'s' if n > 1 else ''} present {words}."))
    return findings


def r4(bundle: dict, table: Table) -> list:
    return _per_vendor("R4", "before_choice", "before any choice", bundle, table)


def r5(bundle: dict, table: Table) -> list:
    # 4A: applied to the after-Reject state as the spec says, banner or not.
    return _per_vendor("R5", "after_reject", "after Reject", bundle, table)


def _norm(label: str) -> str:
    """3A: whole label, case and spacing ignored, curly apostrophe read as straight."""
    return " ".join(label.replace("’", "'").split()).casefold()


_ACCEPT = {_norm(w) for w in ACCEPT}
_REJECT = {_norm(w) for w in REJECT}


def r6(bundle: dict) -> list:
    banner = bundle.get("banner") or {}
    if not banner.get("present"):
        return []  # spec 6.1
    controls = list(enumerate(banner.get("controls", []), 1))  # numbered from 1, as on the bundle page
    accept = [(n, c) for n, c in controls if _norm(c["label"]) in _ACCEPT]
    reject = [(n, c) for n, c in controls if _norm(c["label"]) in _REJECT]
    if not accept:
        return []  # spec 6.2
    if not reject:
        why = "Accept control found; no reject control on the first screen."  # spec 6.3
    elif (any(c["type"] == "button" for _, c in accept)
          and all(c["type"] in ("link", "text") for _, c in reject)):
        kinds = " or ".join(sorted({c["type"] for _, c in reject}))
        why = f"Accept control is a button; reject control is a {kinds}."  # spec 6.4
    else:
        return []  # spec 6.5: colour and size are not even in the bundle
    evidence = ["banner"] + [f"banner#control:{n}" for n, _ in sorted(accept + reject)]
    return [_finding("R6", "consent_banner", evidence, why)]  # spec 6.6: at most one


def find_all(bundle: dict, table: Table) -> list:
    """Every baseline finding for one bundle: R4, then R5, then R6. R1, R2,
    R3 and R7 are never output (spec 7)."""
    return r4(bundle, table) + r5(bundle, table) + r6(bundle)
