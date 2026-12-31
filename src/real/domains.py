"""Tells a real website's own addresses from outside ones.

Own: the registrable domain of the home page with all its subdomains, plus any
second domain Nick has confirmed for the same municipality, with a reason.
Everything else is outside, including suppliers and content networks: the arms
judge, not the capture.

Limitation: a supplier behind a subdomain of the municipality looks like the
site itself, as it would to an ordinary visitor.
"""
import re

# The scorer's rule, on purpose: the capture and the scorer must agree on what
# one domain is (it already knows on.ca, where town.on.ca is one domain).
from src.scoring.match import TWO_PART_SUFFIXES, shorten_domain

OWN, CONFIRMED, OUTSIDE = "own", "confirmed", "outside"

# Words that say "this is a municipality" and not which one.
_GENERIC = re.compile(
    r"municipality|municipalite|corporation|township|regional|region|county|village|"
    r"canton|comte|ville|town|city|twp|of|the|de|la|le"
)
_SHORTEST_NAME = 4  # a shorter remainder would match by chance


class SiteDomains:
    def __init__(self, home_url: str, confirmed: dict[str, str] | None = None):
        """confirmed: {second domain: Nick's short reason}."""
        self.home = shorten_domain(home_url)
        if "." not in self.home or self.home in TWO_PART_SUFFIXES:
            raise ValueError("the home page address has no usable domain")
        self.confirmed = {}
        for domain, reason in (confirmed or {}).items():
            if not reason.strip():
                raise ValueError(f"second domain {domain} needs a reason")
            self.confirmed[shorten_domain(domain)] = reason

    def kind(self, host: str) -> str:
        """own, confirmed (a second domain; stays visible) or outside."""
        domain = shorten_domain(host)
        if domain == self.home:
            return OWN
        return CONFIRMED if domain in self.confirmed else OUTSIDE

    def undecided(self, hosts) -> list[str]:
        """Outside domains whose name resembles the municipality's, so that
        Nick can decide. Only a question: they stay outside until he confirms."""
        name = _core(self.home)
        if len(name) < _SHORTEST_NAME:
            return []
        outside = {shorten_domain(h) for h in hosts if self.kind(h) == OUTSIDE}
        return sorted(d for d in outside if name in _plain(d))


def _plain(domain: str) -> str:
    """The first part of a registrable domain, letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", domain.split(".")[0])


def _core(domain: str) -> str:
    """'townofexample.ca' -> 'example'. Generic words are removed only at the
    start or end: inside a name they are part of it."""
    name = _plain(domain)
    while True:
        shorter = re.sub(rf"^(?:{_GENERIC.pattern})|(?:{_GENERIC.pattern})$", "", name, count=1)
        if shorter == name or len(shorter) < _SHORTEST_NAME:
            return name
        name = shorter
