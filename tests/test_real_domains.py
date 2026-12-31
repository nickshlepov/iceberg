"""Own, confirmed and outside domains of a real website (src/real/domains.py).
All names are made up; nothing is opened."""
import pytest

from src.real.domains import CONFIRMED, OUTSIDE, OWN, SiteDomains


@pytest.mark.parametrize("home, host, expected", [
    ("https://www.exampleville.ca/", "exampleville.ca", OWN),
    ("https://www.exampleville.ca/", "maps.exampleville.ca", OWN),
    ("https://www.exampleville.ca/", "notexampleville.ca", OUTSIDE),
    ("https://www.exampleville.ca/", "exampleville.ca.tracker.example", OUTSIDE),
    # on.ca: the domain has three parts, so two towns are not one site
    ("https://www.exampleville.on.ca/", "forms.exampleville.on.ca", OWN),
    ("https://www.exampleville.on.ca/", "otherville.on.ca", OUTSIDE),
    ("https://exampleville.on.ca/", "exampleville.ca", OUTSIDE),
    ("https://EXAMPLEVILLE.ca/", "www.exampleville.CA", OWN),
])
def test_kind(home, host, expected):
    assert SiteDomains(home).kind(host) == expected


def test_confirmed_second_domain_stays_distinguishable():
    site = SiteDomains("https://exampleville.ca", {"exampleville-recreation.ca": "the town's booking site"})
    assert site.kind("www.exampleville-recreation.ca") == CONFIRMED
    assert site.kind("exampleville.ca") == OWN
    assert site.confirmed == {"exampleville-recreation.ca": "the town's booking site"}


def test_second_domain_needs_a_reason():
    with pytest.raises(ValueError):
        SiteDomains("https://exampleville.ca", {"other.ca": " "})


@pytest.mark.parametrize("home", ["https://on.ca/", "https://intranet/"])
def test_unusable_home_address_is_refused(home):
    with pytest.raises(ValueError):
        SiteDomains(home)


def test_lookalikes_are_asked_about_until_confirmed():
    hosts = ["www.exampleville.on.ca", "examplevillelibrary.ca", "cdn.supplier.example", "maps.exampleville.ca"]
    assert SiteDomains("https://www.exampleville.ca").undecided(hosts) == ["exampleville.on.ca", "examplevillelibrary.ca"]
    decided = {"exampleville.on.ca": "old address", "examplevillelibrary.ca": "town library"}
    assert SiteDomains("https://www.exampleville.ca", decided).undecided(hosts) == []


def test_generic_words_do_not_hide_a_lookalike():
    assert SiteDomains("https://townofsample.ca").undecided(["sampletownship.ca"]) == ["sampletownship.ca"]
    # ... and are not themselves a resemblance
    assert SiteDomains("https://townofsample.ca").undecided(["townofother.ca"]) == []
