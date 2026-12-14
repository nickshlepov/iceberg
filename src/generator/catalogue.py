"""Outside services a generated site can use.

Each entry knows how a real site loads the service, which cookies it sets
(needed to delete them), and what a valid-looking but invalid tracking ID
looks like. Addresses are exactly the ones data/synthetic/stubs/ answers, so
a generated site needs no new stand-in. A new service needs a stub first.

The JavaScript here becomes part of a site, so it must read like ordinary
site code: no comments or names about what the site does wrong.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogueEntry:
    key: str            # name used in specs
    function: str       # JS function suffix, e.g. loadGoogleAnalytics
    id_pattern: str     # the ID's shape
    invalid_ids: tuple  # IDs allowed in synthetic sites: invalid on purpose
    load_js: str        # body of the load function; {id} is the tracking ID
    stop_js: str        # body of the stop function

    def check_id(self, tracking_id: str) -> None:
        if not re.fullmatch(self.id_pattern, tracking_id):
            raise ValueError(f"{self.key}: tracking ID {tracking_id!r} has the wrong shape")
        if tracking_id not in self.invalid_ids:
            # Rule: tracking IDs in synthetic sites are always invalid values.
            raise ValueError(f"{self.key}: tracking ID {tracking_id!r} is not one of the known invalid IDs {self.invalid_ids}")


GOOGLE_ANALYTICS = CatalogueEntry(
    key="google_analytics",
    function="GoogleAnalytics",
    id_pattern=r"G-[A-Z0-9-]+",
    invalid_ids=("G-TEST-ICEBERG",),
    load_js="""\
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    gtag('js', new Date());
    gtag('config', '{id}');
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id={id}';
    document.head.appendChild(s);""",
    stop_js="""\
    window['ga-disable-{id}'] = true;
    document.cookie.split('; ').forEach(function (c) {
      var name = c.split('=')[0];
      if (name === '_ga' || name.indexOf('_ga_') === 0) {
        document.cookie = name + '=; path=/; max-age=0';
      }
    });""",
)

META_PIXEL = CatalogueEntry(
    key="meta_pixel",
    function="MetaPixel",
    id_pattern=r"[0-9]{15,16}",
    invalid_ids=("000000000000000",),
    load_js="""\
    var n = window.fbq = function () {
      n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments);
    };
    n.queue = [];
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://connect.facebook.net/en_US/fbevents.js';
    document.head.appendChild(s);
    fbq('init', '{id}');
    fbq('track', 'PageView');""",
    stop_js="""\
    if (window.fbq) window.fbq.callMethod = function () {};
    document.cookie = '_fbp=; path=/; max-age=0';""",
)

CATALOGUE = {e.key: e for e in (GOOGLE_ANALYTICS, META_PIXEL)}


@dataclass(frozen=True)
class EmbedEntry:
    key: str
    src: str  # address of the embedded page; {bbox} is the map area

    def url(self, bbox: str) -> str:
        return self.src.replace("{bbox}", bbox.replace(",", "%2C"))


# Embedded content. No account IDs, so the invalid-ID rule does not apply;
# use map areas that point at no real place (open water, for example).
EMBEDS = {e.key: e for e in (
    EmbedEntry(key="openstreetmap",
               src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&layer=mapnik"),
)}
