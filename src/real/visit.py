"""One visit to a real website in a fresh Chrome: open, settle, scroll, record.

There is no command here; the "look" and "capture" programs will use it:

    with Visit("https://...") as visit:
        visit.open("https://...")   # loads the page and waits until it settled
        visit.scroll()              # once to the bottom, then settles again
        visit.close_evidence()      # only before a choice: pages opened after
                                    # this are read for their text, not recorded
    visit.record                    # what was seen; complete only after closing

The visit listens and blocks nothing. It records every request the browser
attributes to the page, its frames or its workers, and all cookies the browser
holds. Cookie values and the part of an address after "?" are not kept: no
finding needs them, and they can hold identifiers.

It gives no verdict. Things that went wrong are listed; whether a capture is
complete is decided elsewhere.

Safety: the installed Chrome with its sandbox on, a visible window and an empty
temporary profile that is deleted afterwards. The browser does not hide that it
is automated. Only a test on made-up addresses may run without a window.
"""
import json
import os
import platform
import re
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error, sync_playwright

from src.real.domains import OWN, SiteDomains

VISIT_VERSION = "real-0.5.0"  # 0.5.0: attempts are counted by days; the visit says whether Chrome crashed

# Playwright starts Chrome with a list of switched-off features. This is the
# same list (1.63.0) without ThirdPartyStoragePartitioning, which separates the
# storage of outside companies per website: an ordinary visitor has it on.
# Chrome obeys the last such list; check_command_line() looks at the result.
FEATURES_OFF = [
    "AvoidUnnecessaryBeforeUnloadCheckSync", "DestroyProfileOnBrowserClose",
    "DialMediaRouteProvider", "GlobalMediaControls", "HttpsUpgrades", "LensOverlay",
    "MediaRouter", "PaintHolding", "BlockOriginHeaderModificationOnRedirect", "Translate",
    "AutoDeElevate", "OptimizationHints",
]
MUST_STAY_ON = "ThirdPartyStoragePartitioning"
SANDBOX = True

TICK_SECONDS = 0.25  # how often cookies are looked at while waiting
SCROLL_PAUSE_SECONDS = 0.4
MAX_SCROLL_STEPS = 100  # a page that grows forever must not hold the visit

WEB = ("http", "https", "ws", "wss")
MUST_LOAD = ("script", "document")  # document: the page itself or a frame

# Signs that the website did not show its page but a block or a "verify you are
# human" page. Such a page may go away by itself after a moment, so the visit
# looks for it all the time. Wordings and names are from memory, to be seen in practice.
BLOCK_STATUS = (401, 403, 429, 503)
BLOCK_TEXT = re.compile(
    r"just a moment|checking your browser|(verif\w+|confirm|check\w*)( that| if)? you( a|')re( a| not a)? (human|robot|bot)"
    r"|are you a (human|robot)|access (to this page )?(has been |is )?denied|unusual traffic|you have been blocked"
    r"|request (was )?blocked|attention required|\bun instant\b|v[ée]rifi\w+ que vous [êe]tes (un )?(humain|[êe]tre humain)|acc[èe]s refus[ée]",
    re.I)
BLOCK_ADDRESS = re.compile(r"/chl_page/|captcha-delivery\.com")
BLOCK_LETTERS = 1500  # a longer page is real content that happens to use such words


def this_system() -> dict:
    """The operating system: a website can see it and might answer differently."""
    return {"name": platform.system(), "version": platform.mac_ver()[0] or platform.version(),
            "machine": platform.machine()}


class VisitRefused(Exception):
    """The visit must not start; the message says why."""


@dataclass(frozen=True)
class Limits:
    """A page has settled when, for `quiet` seconds, no new outside domain and
    no new cookie appeared and no script or frame was loading."""
    quiet: float = 5
    minimum: float = 10
    maximum: float = 45


def refuse_if_key_file_named() -> None:
    """Unknown websites and API keys must not meet in one session. Looks only
    at whether the variable exists, never at its value."""
    if "ICEBERG_ENV_FILE" in os.environ:
        raise VisitRefused("ICEBERG_ENV_FILE is set in this terminal; open a new terminal without it")


def check_command_line(command_line: str, windowless: bool = False) -> None:
    """Refuse unless Chrome really runs as intended. Reads the command line
    Chrome itself reports, so a change in Playwright cannot go unnoticed."""
    if ("--headless" in command_line) != windowless:
        raise VisitRefused("Chrome is running " + ("with a window" if windowless else "without a window"))
    if "--no-sandbox" in command_line:
        raise VisitRefused("Chrome is running without its sandbox")
    last = command_line.rsplit("--disable-features=", 1)
    if len(last) == 2 and MUST_STAY_ON in last[1].split(" --")[0]:
        raise VisitRefused(f"{MUST_STAY_ON} is switched off, unlike in ordinary Chrome")


class Visit:
    def __init__(self, home_url: str, confirmed: dict[str, str] | None = None,
                 limits: Limits = Limits(), test_hosts: list[str] | None = None, windowless: bool = False):
        """test_hosts: for tests only. These names lead to this computer and
        every other name to nowhere, so no test can reach the internet.
        windowless: no window appears; refused unless test_hosts is given,
        because a website may treat a browser without a window differently."""
        self.domains = SiteDomains(home_url, confirmed)
        self.limits = limits
        self.test_hosts = test_hosts
        self.windowless = windowless
        self.phase = "before_click"  # the banner step changes it at the click
        self.record = {
            "visit_version": VISIT_VERSION,
            "test": test_hosts is not None,  # a test visit can never pass as a real one
            "browser": None,
            "system": this_system(),
            "limits": asdict(limits),
            "pages": [],            # one entry per opened page
            "settling": [],         # one entry per wait
            "arrivals": [],         # when each new outside domain and cookie appeared
            "requests": [],
            "cookies": [],
            "not_loaded": [],       # scripts and frames that failed
            "blocks": [],           # signs of a block, also while the notice was read
            "banner_checks": [],    # was the banner as confirmed? written by the banner step
            "other_windows": [],    # windows the site opened; closed at once
            "refused_downloads": [],
            "evidence_closed": False,
            # What happened while the notice was read, after the evidence was
            # closed. No requests and no cookies: they say nothing about a visitor
            # who only opens the home page.
            "reading": {"pages": [], "settling": [], "not_loaded": [], "other_windows": [], "refused_downloads": []},
            "not_explained": None,  # hosts only in Chrome's own list; None: no list
            "profile_deleted": False,
            "ended": None,          # Chrome ended before the visit did: "crashed" or "closed" (by hand)
            "problems": [],         # technical failures
        }
        self._log = self.record     # where pages and failures are written now
        self._reading_hosts = set()

    # --- start and end ---

    def __enter__(self):
        refuse_if_key_file_named()
        if self.windowless and self.test_hosts is None:
            raise VisitRefused("a real visit needs a visible window; only tests may run without one")
        self._folder = Path(tempfile.mkdtemp(prefix="iceberg-visit-"))
        self._pw = self._context = self.page = None
        try:
            self._pw = sync_playwright().start()
            self._launch()
        except BaseException:
            self._close()
            raise
        return self

    def __exit__(self, kind, error, trace):
        if error is not None:
            self.record["problems"].append(f"stopped: {kind.__name__}")
        self._close()

    def _launch(self):
        args = [
            "--disable-features=" + ",".join(FEATURES_OFF),
            f"--log-net-log={self._folder / 'connections.json'}",
        ]
        if self.test_hosts is not None:
            rules = [f"MAP {h} 127.0.0.1" for h in self.test_hosts]
            args.append("--host-resolver-rules=" + ", ".join(rules + ["MAP * ~NOTFOUND", "EXCLUDE 127.0.0.1"]))
        # An ordinary but empty profile in our own folder, rather than
        # Playwright's usual off-the-record context: closer to a visitor's
        # browser, and we can check that it is deleted.
        self._context = self._pw.chromium.launch_persistent_context(
            self._folder / "profile", channel="chrome", headless=self.windowless,
            chromium_sandbox=SANDBOX, accept_downloads=False, args=args,
        )
        first = self._context.pages[0]
        first.goto("chrome://version")
        check_command_line(first.locator("#command_line").inner_text(), self.windowless)
        self.record["browser"] = self._context.browser.version
        self._context.grant_permissions([])  # grant nothing: every request is denied

        self.page = self._context.new_page()
        first.close()
        self._opened = time.monotonic()
        self._last_new = self._opened
        self._loading, self._failed = {}, set()
        self._seen_domains, self._seen_cookies, self._extra_pages = set(), set(), []
        self._context.on("page", lambda p: self._extra_pages.append(p))
        self._context.on("request", self._on_request)
        self._context.on("response", self._on_response)
        self._context.on("requestfinished", self._loading_ended)
        self._context.on("requestfailed", self._on_failed)
        self.page.on("websocket", lambda ws: self._add_request(ws.url, "websocket", "page"))
        self.page.on("download", lambda d: self._log["refused_downloads"].append(_place(d.url)))
        self.page.on("crash", lambda _: self.record["problems"].append("the page crashed"))

    def _close(self):
        """Always runs. The profile is deleted even if the browser misbehaves."""
        gone = self._context is not None and self._gone()
        for thing, stop in ((self._context, "close"), (self._pw, "stop")):
            try:
                if thing is not None:
                    getattr(thing, stop)()
            except Exception as e:
                self.record["problems"].append(f"browser did not close properly: {type(e).__name__}")
        if gone:
            self.record["ended"] = self._how_it_ended()
            self.record["problems"].append(f"Chrome {self.record['ended']} during the visit")
        self.record["not_explained"] = self._not_explained()
        for _ in range(20):  # the system may hold files for a moment after Chrome ends
            shutil.rmtree(self._folder, ignore_errors=True)
            if not self._folder.exists():
                break
            time.sleep(0.25)
        self.record["profile_deleted"] = not self._folder.exists()
        if not self.record["profile_deleted"]:
            self.record["problems"].append("the temporary profile could not be deleted")

    def _gone(self) -> bool:
        """If a window is closed by hand, its page goes first and Chrome still answers
        for a moment; then it is asked again, for two seconds at most."""
        for _ in range(8):
            try:
                self._context.cookies()
            except Error:
                return True
            if self.page is None or not self.page.is_closed():
                return False
            time.sleep(0.25)
        return False

    def _how_it_ended(self) -> str:
        """Chrome itself notes in its profile that it was closed in the ordinary
        way. Without that note it crashed, or the system ended it. The difference
        matters: a window closed by hand is no failure on our side."""
        for _ in range(8):  # the note may come a moment later
            try:
                notes = json.loads((self._folder / "profile" / "Default" / "Preferences").read_text(encoding="utf-8"))
                if notes["profile"]["exit_type"] == "Normal":
                    return "closed"
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.25)
        return "crashed"

    # --- what a visit does ---

    def close_evidence(self):
        """From here on no request and no cookie is recorded, so that the privacy
        pages can be read in the same browser. Only in a visit without a choice:
        what loads after Reject or Accept is evidence to the end."""
        if self.phase != "before_click" or "choice" in self.record:
            raise RuntimeError("evidence is closed early only in the visit before a choice")
        if not self.record["evidence_closed"]:
            self._tick(TICK_SECONDS)  # what has just happened still counts
            self.record["evidence_closed"] = True
            self._log = self.record["reading"]

    def open(self, url: str) -> dict:
        """Load a page and wait until it has settled."""
        self._start_wait()
        entry = {"asked": _place(url), "arrived": None, "status": None, "error": None}
        self._log["pages"].append(entry)
        try:
            # "commit": the page has begun to arrive. The rest of the waiting
            # is ours, so the time limit covers slow pages too.
            self.page.goto(url, wait_until="commit", timeout=self.limits.maximum * 1000)
        except Error as e:
            entry["error"] = e.message.splitlines()[0].split(" at http")[0]
        self._wait("open", self.limits.minimum)
        entry["arrived"] = _place(self.page.url)
        return entry

    def scroll(self) -> dict:
        """One slow scroll to the bottom, as a visitor would, then settle
        again: maps, videos and feeds often load only now."""
        self._start_wait()
        state, steps = None, 0
        while steps < MAX_SCROLL_STEPS:
            state = self.page.evaluate("""() => {
                const e = document.scrollingElement || document.documentElement;
                e.scrollBy({top: innerHeight * 0.8, behavior: "instant"});
                return {pixels: Math.round(e.scrollTop),
                        bottom: e.scrollTop + e.clientHeight >= e.scrollHeight - 2};
            }""")
            steps += 1
            self._tick(SCROLL_PAUSE_SECONDS)
            if state["bottom"]:
                break
        entry = self._wait("scroll", 0)
        entry.update(state)  # kept: a page that did not move, or never ended, can be noticed
        return entry

    def settle(self, after: str) -> dict:
        """Wait until the page has settled again, for example after a click."""
        self._start_wait()
        return self._wait(after, 0)

    # --- settling ---

    def _start_wait(self):
        self._wait_from = self._last_new = time.monotonic()

    def _wait(self, after: str, minimum: float) -> dict:
        limits, start = self.limits, self._wait_from
        while True:
            self._tick(TICK_SECONDS)
            now = time.monotonic()
            settled = now - start >= minimum and now - self._last_new >= limits.quiet
            if settled or now - start >= limits.maximum:
                break
        entry = {
            "after": after,
            "settled": settled,
            "seconds": round(now - start, 1),
            "still_loading": [] if settled else sorted({_place(r.url) for r in self._loading}),
        }
        self._log["settling"].append(entry)
        return entry

    def _tick(self, seconds: float):
        """Let the browser work for a moment, then look at what changed."""
        self.page.wait_for_timeout(seconds * 1000)
        while self._extra_pages:
            extra = self._extra_pages.pop()
            self._log["other_windows"].append(_place(extra.url))
            extra.close()
        for c in self._context.cookies():
            key = (c["name"], c["domain"], c["path"], c.get("partitionKey"))
            if key not in self._seen_cookies:
                self._seen_cookies.add(key)
                self._arrived("cookie", c["name"])
        if not self.record["evidence_closed"]:
            self.record["cookies"] = self._cookies()
        self._look_for_block()
        # A frame the page has removed will never finish loading.
        for r in [r for r in self._loading if _frame_gone(r)]:
            del self._loading[r]
        if self._loading:
            self._last_new = time.monotonic()

    def _look_for_block(self):
        try:
            title, text = self.page.evaluate(
                "() => [document.title, document.body ? document.body.innerText.slice(0, 5000) : '']")
        except Error:
            return  # the page is just changing; the next look is a moment away
        sign = BLOCK_TEXT.search(f"{title}\n{text}")
        if sign and len(text) < BLOCK_LETTERS:
            self._block(self.page.url, f"the page says {' '.join(sign.group().split())!r}")

    def _block(self, url: str, sign: str):
        entry = {"page": _place(url), "sign": sign}
        if entry not in self.record["blocks"]:
            self.record["blocks"].append(entry)

    def _arrived(self, what: str, name: str):
        self._last_new = time.monotonic()
        if not self.record["evidence_closed"]:
            self.record["arrivals"].append(
                {"seconds": round(self._last_new - self._opened, 1), "what": what, "name": name})

    # --- recording ---

    def _source(self, request) -> str | None:
        """page, frame or worker; None if the request belongs to another window."""
        if request.service_worker:
            return "worker"
        try:
            frame = request.frame
        except Error:  # a new window that has no page yet
            return None
        if frame.page != self.page:
            return None
        return "page" if frame == self.page.main_frame else "frame"

    def _on_request(self, request):
        source = self._source(request)
        if source and urlsplit(request.url).scheme in WEB:
            self._add_request(request.url, request.resource_type, source)
            if request.resource_type in MUST_LOAD:
                self._loading[request] = True
                self._last_new = time.monotonic()

    def _add_request(self, url: str, resource_type: str, source: str):
        parts = urlsplit(url)
        host = parts.hostname or ""
        if BLOCK_ADDRESS.search(host + parts.path):
            self._block(self.page.url, "a page that checks for humans was loaded")
        kind = self.domains.kind(host)
        if self.record["evidence_closed"]:
            self._reading_hosts.add(host)
        else:
            self.record["requests"].append({
                "host": host, "path": parts.path, "resource_type": resource_type,
                "phase": self.phase, "source": source, "domain": kind,
            })
        if kind != OWN and host not in self._seen_domains:
            self._seen_domains.add(host)
            self._arrived("domain", host)

    def _on_response(self, response):
        # Taken here and not from goto(): for an error with an empty page Chrome
        # shows its own error page, and goto() then gives no status at all.
        if response.request.is_navigation_request() and self._source(response.request) == "page":
            if self._log["pages"]:
                self._log["pages"][-1]["status"] = response.status
            if response.status in BLOCK_STATUS:
                self._block(response.url, f"HTTP {response.status}")
        if response.status >= 400:
            self._not_loaded(response.request, f"HTTP {response.status}")

    def _loading_ended(self, request):
        # The quiet time starts again here. Otherwise a page whose server took
        # long to answer would count as settled the moment it arrives.
        if self._loading.pop(request, None):
            self._last_new = time.monotonic()

    def _on_failed(self, request):
        self._loading_ended(request)
        self._not_loaded(request, request.failure or "failed")

    def _not_loaded(self, request, why: str):
        # Chrome may report one failure twice (an HTTP error, then "aborted").
        if request in self._failed:
            return
        if request.resource_type in MUST_LOAD and self._source(request):
            self._failed.add(request)
            self._log["not_loaded"].append(
                {"address": _place(request.url), "resource_type": request.resource_type, "why": why})

    def _cookies(self) -> list[dict]:
        now = time.time()
        return sorted(({
            "name": c["name"], "domain": c["domain"], "path": c["path"],
            "expires_in_days": None if c["expires"] in (-1, None) else round((c["expires"] - now) / 86400, 1),
            "http_only": c["httpOnly"],
            # Set by an outside company for use on this website only.
            "partitioned": bool(c.get("partitionKey")),
        } for c in self._context.cookies()), key=lambda c: (c["name"], c["domain"], c["path"]))

    def _not_explained(self) -> list[str] | None:
        """Second look: hosts in Chrome's own connection list that our record
        lacks. Never evidence, since Chrome's own traffic is in there too."""
        try:
            log = json.loads((self._folder / "connections.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        start = log["constants"]["logEventTypes"]["URL_REQUEST_START_JOB"]
        urls = [e["params"]["url"] for e in log["events"] if e["type"] == start and "url" in e.get("params", {})]
        hosts = {urlsplit(u).hostname for u in urls if urlsplit(u).scheme in WEB}
        return sorted(hosts - {r["host"] for r in self.record["requests"]} - self._reading_hosts - {None})


def _place(url: str) -> str:
    """An address without its query, port or login part."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.hostname or ''}{parts.path}"


def _frame_gone(request) -> bool:
    if request.service_worker:
        return False
    try:
        return request.frame.is_detached()
    except Error:
        return False
