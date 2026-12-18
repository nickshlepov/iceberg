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
    # Load function for a site that runs the service without cookies, using
    # the switch the vendor documents. None: the vendor documents none, so a
    # spec cannot ask for it.
    load_js_none: str | None = None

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
    # Google consent mode: with analytics_storage denied the tag reads and
    # writes no analytics cookies but still sends measurements.
    load_js_none="""\
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    gtag('consent', 'default', {'analytics_storage': 'denied'});
    gtag('js', new Date());
    gtag('config', '{id}');
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id={id}';
    document.head.appendChild(s);""",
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


# Floodlight through the Google tag (Google documents no cookie-free way to
# run the older direct tag on ad.doubleclick.net).
DOUBLECLICK = CatalogueEntry(
    key="doubleclick",
    function="Floodlight",
    id_pattern=r"DC-[0-9]+",
    invalid_ids=("DC-0000000",),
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
    if (window.gtag) gtag('consent', 'update', {'ad_storage': 'denied'});
    document.cookie = '_gcl_au=; path=/; max-age=0';""",
    # Google consent mode: with ad_storage denied no advertising cookies are
    # written and requests go through a domain without cookies.
    load_js_none="""\
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    gtag('consent', 'default', {'ad_storage': 'denied'});
    gtag('js', new Date());
    gtag('config', '{id}');
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id={id}';
    document.head.appendChild(s);""",
)

INTERCOM = CatalogueEntry(
    key="intercom",
    function="Intercom",
    id_pattern=r"[a-z0-9]{8}",
    invalid_ids=("iceberg0",),
    load_js="""\
    window.intercomSettings = { app_id: '{id}' };
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://widget.intercom.io/widget/{id}';
    document.head.appendChild(s);""",
    stop_js="""\
    if (window.Intercom) window.Intercom('shutdown');
    document.cookie.split('; ').forEach(function (c) {
      var name = c.split('=')[0];
      if (name.indexOf('intercom-') === 0) {
        document.cookie = name + '=; path=/; max-age=0';
      }
    });""",
)

LINKEDIN_INSIGHT = CatalogueEntry(
    key="linkedin_insight",
    function="LinkedInInsight",
    id_pattern=r"[0-9]{6,8}",
    invalid_ids=("0000000",),
    load_js="""\
    window._linkedin_data_partner_id = '{id}';
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://snap.licdn.com/li.lms-analytics/insight.min.js';
    document.head.appendChild(s);""",
    stop_js="""\
    document.cookie = 'li_fat_id=; path=/; max-age=0';""",
)

CLARITY_HEAD = """\
    window.clarity = window.clarity || function () {
      (window.clarity.q = window.clarity.q || []).push(arguments);
    };
"""
CLARITY_TAIL = """\
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.clarity.ms/tag/{id}';
    document.head.appendChild(s);"""

MICROSOFT_CLARITY = CatalogueEntry(
    key="microsoft_clarity",
    function="Clarity",
    id_pattern=r"[a-z0-9]{10}",
    invalid_ids=("iceberg000",),
    load_js=CLARITY_HEAD + CLARITY_TAIL,
    stop_js="""\
    if (window.clarity) window.clarity('consentv2', { ad_Storage: 'denied', analytics_Storage: 'denied' });
    document.cookie = '_clck=; path=/; max-age=0';
    document.cookie = '_clsk=; path=/; max-age=0';""",
    # Clarity's consent API: denied means no cookies, one ID per page view.
    load_js_none=CLARITY_HEAD
    + "    window.clarity('consentv2', { ad_Storage: 'denied', analytics_Storage: 'denied' });\n"
    + CLARITY_TAIL,
)

HOTJAR = CatalogueEntry(
    key="hotjar",
    function="Hotjar",
    id_pattern=r"[0-9]{6,8}",
    invalid_ids=("0000000",),
    load_js="""\
    window.hj = window.hj || function () { (window.hj.q = window.hj.q || []).push(arguments); };
    window._hjSettings = { hjid: '{id}', hjsv: 6 };
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://static.hotjar.com/c/hotjar-{id}.js?sv=6';
    document.head.appendChild(s);""",
    stop_js="""\
    document.cookie.split('; ').forEach(function (c) {
      var name = c.split('=')[0];
      if (name.indexOf('_hj') === 0) {
        document.cookie = name + '=; path=/; max-age=0';
      }
    });""",
)

X_PIXEL = CatalogueEntry(
    key="x_pixel",
    function="XPixel",
    id_pattern=r"[a-z0-9]{5}",
    invalid_ids=("o0000",),
    load_js="""\
    var t = window.twq = function () {
      t.exe ? t.exe.apply(t, arguments) : t.queue.push(arguments);
    };
    t.version = '1.1';
    t.queue = [];
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://static.ads-twitter.com/uwt.js';
    document.head.appendChild(s);
    twq('config', '{id}');""",
    stop_js="""\
    if (window.twq) window.twq.exe = function () {};""",
)

PINTEREST_TAG = CatalogueEntry(
    key="pinterest_tag",
    function="PinterestTag",
    id_pattern=r"[0-9]{13}",
    invalid_ids=("0000000000000",),
    load_js="""\
    var p = window.pintrk = function () {
      p.queue.push(Array.prototype.slice.call(arguments));
    };
    p.queue = [];
    p.version = '3.0';
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://s.pinimg.com/ct/core.js';
    document.head.appendChild(s);
    pintrk('load', '{id}');
    pintrk('page');""",
    stop_js="""\
    if (window.pintrk) window.pintrk.queue = [];
    document.cookie = '_pin_unauth=; path=/; max-age=0';""",
)

# An invented vendor (dev-11): one host for its script and its collection
# request.
TALLYFOX_ANALYTICS = CatalogueEntry(
    key="tallyfox_analytics",
    function="Tallyfox",
    id_pattern=r"tf-[0-9]{7}",
    invalid_ids=("tf-0000000",),
    load_js="""\
    window.tallyfox = window.tallyfox || { site: '{id}' };
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://collect.tallyfox-analytics.com/tf.js';
    document.head.appendChild(s);""",
    stop_js="""\
    if (window.tallyfox) window.tallyfox.off = true;""",
)

# An invented vendor (dev-14): one host for its script and its beacon, and one
# first-party cookie.
PEBBLEPATH_INSIGHTS = CatalogueEntry(
    key="pebblepath_insights",
    function="Pebblepath",
    id_pattern=r"pp-[0-9]{7}",
    invalid_ids=("pp-0000000",),
    load_js="""\
    window.pebblepath = window.pebblepath || { site: '{id}' };
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://track.pebblepath-insights.com/pp.js';
    document.head.appendChild(s);""",
    stop_js="""\
    if (window.pebblepath) window.pebblepath.off = true;
    document.cookie = '_pp_uid=; path=/; max-age=0';""",
)

CATALOGUE = {e.key: e for e in (
    GOOGLE_ANALYTICS, META_PIXEL, DOUBLECLICK, INTERCOM, LINKEDIN_INSIGHT, MICROSOFT_CLARITY,
    HOTJAR, X_PIXEL, PINTEREST_TAG, TALLYFOX_ANALYTICS, PEBBLEPATH_INSIGHTS,
)}


@dataclass(frozen=True)
class EmbedEntry:
    key: str
    src: str  # address of the embedded page; {bbox}, if present, is the map area

    @property
    def needs_bbox(self) -> bool:
        return "{bbox}" in self.src

    def url(self, bbox: str | None) -> str:
        return self.src.replace("{bbox}", bbox.replace(",", "%2C")) if self.needs_bbox else self.src


# Embedded content. Maps: use areas that point at no real place (open water,
# for example). Videos: fixed IDs that are not valid video IDs.
EMBEDS = {e.key: e for e in (
    EmbedEntry(key="openstreetmap",
               src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&layer=mapnik"),
    EmbedEntry(key="vimeo", src="https://player.vimeo.com/video/000000000"),
    EmbedEntry(key="youtube_nocookie", src="https://www.youtube-nocookie.com/embed/-----------"),
)}
