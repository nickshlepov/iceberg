"""The visit to a real website (src/real/visit.py), tried on local pages only.

Made-up names ending in .localhost lead to this computer; the browser is told
that every other name does not exist, so nothing here reaches the internet.

Chrome runs without a window here, so that nothing appears in front of Nick; only
test_permissions_are_refused opens one, because it would prove nothing otherwise.
Real captures use a window, so before capture code is committed the tests also
run once with windows. This setting brings them back (PowerShell):

    $env:ICEBERG_SHOW_WINDOWS = "1"

Waiting times are shortened. The approved times are checked separately.
"""
import http.server
import os
import threading
import time

import pytest

from src.real import visit as visit_module
from src.real.visit import Limits, Visit, VisitRefused, check_command_line

TOWN, TRACKER, WIDGET, LATE = "town.localhost", "tracker.localhost", "widget.localhost", "late.localhost"
HOSTS = [TOWN, "www." + TOWN, TRACKER, WIDGET, LATE]
QUICK = Limits(quiet=1, minimum=1, maximum=5)
OUTSIDE_COOKIE = "SameSite=None; Secure; Path=/; Max-Age=86400"


def windowless():
    return os.environ.get("ICEBERG_SHOW_WINDOWS") != "1"


class LocalWeb:
    """All local pages on one port. add() registers an answer for host + path."""

    def __init__(self):
        self.answers = {}
        web = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                host = self.headers["Host"].split(":")[0]
                found = web.answers.get((host, self.path.split("?")[0]))
                if found is None:
                    found = {"body": "", "type": "text/plain", "status": 404, "wait": 0, "headers": []}
                time.sleep(found["wait"])
                body = found["body"].replace("PORT", str(web.port)).encode()
                try:
                    self.send_response(found["status"])
                    self.send_header("Content-Type", found["type"])
                    self.send_header("Content-Length", str(len(body)))
                    for name, value in found["headers"]:
                        self.send_header(name, value.replace("PORT", str(web.port)))
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass  # the browser closed the connection

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def add(self, host, path, body="", type="text/html", status=200, wait=0, headers=()):
        self.answers[(host, path)] = dict(body=body, type=type, status=status, wait=wait, headers=headers)

    def script(self, host, path, body="", **more):
        self.add(host, path, body, type="text/javascript", **more)

    def url(self, host=TOWN, path="/"):
        return f"http://{host}:{self.port}{path}"

    def visit(self, limits=QUICK, **more):
        return Visit(self.url(), limits=limits, test_hosts=HOSTS, **{"windowless": windowless(), **more})


@pytest.fixture
def web():
    local = LocalWeb()
    yield local
    local.server.shutdown()
    local.server.server_close()


def hosts_of(record, domain="outside"):
    return {r["host"] for r in record["requests"] if r["domain"] == domain}


def cookies_of(record):
    return {c["name"]: c for c in record["cookies"]}


# --- recording ---

def test_records_requests_and_cookies_of_all_domains(web):
    web.add(TOWN, "/", f"""<title>Town</title>
        <script src="http://www.{TOWN}:PORT/own.js"></script>
        <script src="http://{TRACKER}:PORT/t.js?visitor=12345"></script>
        <iframe src="http://{WIDGET}:PORT/frame"></iframe>""",
            headers=[("Set-Cookie", "own_hidden=1; HttpOnly; Path=/")])
    web.script("www." + TOWN, "/own.js", "document.cookie = 'own_script=1; path=/; max-age=864000'")
    web.script(TRACKER, "/t.js", headers=[("Set-Cookie", "outside=secretvalue; " + OUTSIDE_COOKIE)])
    # The frame loads one more outside domain and sets a cookie of its own.
    web.add(WIDGET, "/frame", f'<script src="http://{LATE}:PORT/in-frame.js"></script>',
            headers=[("Set-Cookie", "from_frame=1; " + OUTSIDE_COOKIE),
                     ("Set-Cookie", "kept_apart=1; Partitioned; " + OUTSIDE_COOKIE)])
    web.script(LATE, "/in-frame.js")
    with web.visit() as visit:
        page = visit.open(web.url())
    record = visit.record

    assert page == {"asked": f"http://{TOWN}/", "arrived": f"http://{TOWN}/", "status": 200, "error": None}
    assert hosts_of(record) == {TRACKER, WIDGET, LATE}
    assert hosts_of(record, "own") == {TOWN, "www." + TOWN}
    assert next(r for r in record["requests"] if r["host"] == LATE)["source"] == "frame"

    cookies = cookies_of(record)
    assert set(cookies) == {"own_hidden", "own_script", "outside", "from_frame", "kept_apart"}
    assert cookies["outside"]["domain"] == TRACKER and cookies["from_frame"]["domain"] == WIDGET
    assert cookies["own_hidden"]["http_only"] and cookies["own_hidden"]["expires_in_days"] is None
    assert cookies["own_script"]["expires_in_days"] == 10.0
    assert [n for n, c in cookies.items() if c["partitioned"]] == ["kept_apart"]
    # Neither cookie values nor the part after "?" are kept.
    assert "secretvalue" not in str(record) and "12345" not in str(record)
    assert record["problems"] == [] and record["not_loaded"] == [] and record["settling"][0]["settled"]


def test_redirects_are_followed_and_each_step_recorded(web):
    web.add(TOWN, "/", status=302, headers=[("Location", f"http://www.{TOWN}:PORT/home")])
    web.add("www." + TOWN, "/home", f'<img src="http://{TRACKER}:PORT/pixel">')
    web.add(TRACKER, "/pixel", status=302, headers=[("Location", f"http://{LATE}:PORT/pixel")])
    web.add(LATE, "/pixel", type="image/gif")
    with web.visit() as visit:
        page = visit.open(web.url())
    assert page["arrived"] == f"http://www.{TOWN}/home"
    assert hosts_of(visit.record) == {TRACKER, LATE}
    assert visit.record["settling"][0]["settled"]


def test_worker_and_websocket_are_recorded(web):
    web.add(TOWN, "/", f"""<script>
        navigator.serviceWorker.register('/worker.js');
        new WebSocket('ws://{WIDGET}:PORT/socket');</script>""")
    web.script(TOWN, "/worker.js",
               f"self.addEventListener('install', e => e.waitUntil(fetch('http://{TRACKER}:PORT/w', {{mode: 'no-cors'}})))")
    web.add(TRACKER, "/w")
    with web.visit() as visit:
        visit.open(web.url())
    found = {(r["host"], r["source"], r["resource_type"]) for r in visit.record["requests"]}
    assert (TRACKER, "worker", "fetch") in found
    assert (WIDGET, "page", "websocket") in found


def test_phase_marks_requests_after_a_click(web):
    web.add(TOWN, "/", f"""<button onclick="fetch('http://{TRACKER}:PORT/after', {{mode: 'no-cors'}})">Go</button>""")
    web.add(TRACKER, "/after")
    with web.visit() as visit:
        visit.open(web.url())
        visit.phase = "after_click"
        visit.page.click("button")
        visit.settle("click")
    assert [(r["host"], r["phase"]) for r in visit.record["requests"] if r["domain"] == "outside"] == [(TRACKER, "after_click")]


def test_two_visits_share_nothing(web):
    web.add(TOWN, "/", "<script>document.cookie = 'n' + document.cookie.length + '=1; path=/; max-age=9999'</script>")
    for _ in range(2):
        with web.visit() as visit:
            visit.open(web.url())
        assert set(cookies_of(visit.record)) == {"n0"}
        assert visit.record["profile_deleted"] and not visit._folder.exists()


def test_outside_storage_is_separate_per_website(web):
    """As in ordinary Chrome: what the widget stores on one website it cannot
    read on another. Playwright switches this off unless told otherwise."""
    frame = f'<iframe src="http://{WIDGET}:PORT/frame"></iframe>'
    web.add(TOWN, "/", frame)
    web.add(LATE, "/", frame)
    web.add(WIDGET, "/frame", "<script>fetch('/found-' + localStorage.length); localStorage.setItem('id', '1')</script>")
    for path in ("/found-0", "/found-1"):
        web.add(WIDGET, path)
    with web.visit() as visit:
        for host in (TOWN, LATE, TOWN):
            visit.open(web.url(host))
    found = [r["path"] for r in visit.record["requests"] if r["path"].startswith("/found")]
    assert found == ["/found-0", "/found-0", "/found-1"]  # empty, empty on another site, kept on the first


# --- settling ---

def test_approved_times():
    assert Limits() == Limits(quiet=5, minimum=10, maximum=45)


def test_waits_for_a_slow_script_and_what_it_loads(web):
    # The script takes longer than the quiet time, so silence alone is not enough.
    web.add(TOWN, "/", f'<script async src="http://{TRACKER}:PORT/slow.js"></script>')
    web.script(TRACKER, "/slow.js", f"new Image().src = 'http://{LATE}:PORT/pixel'", wait=2)
    web.add(LATE, "/pixel", type="image/gif")
    with web.visit() as visit:
        visit.open(web.url())
    assert LATE in hosts_of(visit.record)
    assert visit.record["settling"][0]["settled"] and visit.record["settling"][0]["seconds"] >= 3


@pytest.mark.parametrize("body", [
    "<script>let n = 0; setInterval(() => document.cookie = 'c' + n++ + '=1', 300)</script>",
    f'<script async src="http://{TRACKER}:PORT/endless.js"></script>',
], ids=["new cookies all the time", "a script that never arrives"])
def test_page_that_never_settles(web, body):
    web.add(TOWN, "/", body)
    web.script(TRACKER, "/endless.js", wait=15)
    # Quiet time well above the 0.3 seconds, so a busy computer changes nothing.
    with web.visit(Limits(quiet=2, minimum=1, maximum=6)) as visit:
        visit.open(web.url())
    waited = visit.record["settling"][0]
    assert not waited["settled"] and 6 <= waited["seconds"] < 9
    assert waited["still_loading"] == ([f"http://{TRACKER}/endless.js"] if "endless" in body else [])


def test_quiet_time_starts_when_a_slow_page_arrives(web):
    # The server answers later than the quiet time; the page then needs a moment.
    web.add(TOWN, "/", f"<script>setTimeout(() => fetch('http://{LATE}:PORT/x', {{mode: 'no-cors'}}), 500)</script>", wait=3)
    web.add(LATE, "/x")
    with web.visit(Limits(quiet=2, minimum=1, maximum=15)) as visit:
        visit.open(web.url())
    assert LATE in hosts_of(visit.record)
    assert visit.record["settling"][0]["settled"] and visit.record["settling"][0]["seconds"] >= 5


def test_repeated_signals_to_a_known_domain_do_not_count(web):
    web.add(TOWN, "/", f"<script>setInterval(() => fetch('http://{TRACKER}:PORT/beat', {{mode: 'no-cors'}}), 200)</script>")
    web.add(TRACKER, "/beat")
    with web.visit() as visit:
        visit.open(web.url())
    assert visit.record["settling"][0]["settled"]
    assert len([a for a in visit.record["arrivals"] if a["name"] == TRACKER]) == 1


def test_minimum_time_is_kept(web):
    web.add(TOWN, "/", "quiet page")
    with web.visit(Limits(quiet=0.5, minimum=3, maximum=5)) as visit:
        visit.open(web.url())
    assert visit.record["settling"][0]["seconds"] >= 3


def test_scrolling_loads_what_waits_below(web):
    web.add(TOWN, "/", f"""<div style="height:4000px">top</div><div id=end></div><script>
        new IntersectionObserver((e, o) => {{ if (e[0].isIntersecting) {{ o.disconnect();
            document.body.append(Object.assign(document.createElement('iframe'), {{src: 'http://{WIDGET}:PORT/map'}})) }} }})
        .observe(document.getElementById('end'))</script>""")
    web.add(WIDGET, "/map", "a map")
    with web.visit() as visit:
        visit.open(web.url())
        assert hosts_of(visit.record) == set()
        scrolled = visit.scroll()
    assert hosts_of(visit.record) == {WIDGET}
    assert scrolled["bottom"] and scrolled["pixels"] > 3000 and scrolled["settled"]


# --- things that go wrong ---

def test_failed_scripts_and_frames_are_listed(web):
    web.add(TOWN, "/", f"""<script src="http://{TRACKER}:PORT/missing.js"></script>
        <script src="http://nowhere.example/x.js"></script>
        <iframe src="http://{WIDGET}:PORT/broken"></iframe>
        <img src="http://{TRACKER}:PORT/missing.png">""")
    web.add(WIDGET, "/broken", status=500)
    with web.visit() as visit:
        visit.open(web.url())
    assert len(visit.record["not_loaded"]) == 3  # each failure once
    failed = {(f["address"], f["resource_type"], f["why"]) for f in visit.record["not_loaded"]}
    assert failed == {  # the missing picture is not among them: only scripts and frames matter
        (f"http://{TRACKER}/missing.js", "script", "HTTP 404"),
        ("http://nowhere.example/x.js", "script", "net::ERR_NAME_NOT_RESOLVED"),
        (f"http://{WIDGET}/broken", "document", "HTTP 500"),
    }
    # An attempt counts as a request, even if nobody answered.
    assert "nowhere.example" in hosts_of(visit.record)


def test_page_that_does_not_exist_is_reported(web):
    web.add(TOWN, "/blocked", "Access denied", status=403)
    with web.visit() as visit:
        blocked = visit.open(web.url(path="/blocked"))
        empty = visit.open(web.url(path="/no-such-page"))  # an error without any text
        nowhere = visit.open("http://nowhere.example/")
    assert blocked["status"] == 403 and blocked["error"] is None
    assert empty["status"] == 404 and empty["error"]
    assert nowhere["status"] is None and "ERR_NAME_NOT_RESOLVED" in nowhere["error"]


def test_error_during_a_visit_is_noted_and_cleaned_up(web):
    web.add(TOWN, "/", "page")
    with pytest.raises(RuntimeError):
        with web.visit() as visit:
            visit.open(web.url())
            raise RuntimeError("made up")
    assert visit.record["problems"] == ["stopped: RuntimeError"]
    assert visit.record["profile_deleted"]


# --- safety ---

def test_refuses_while_the_key_file_is_named(monkeypatch):
    monkeypatch.setenv("ICEBERG_ENV_FILE", "made-up value")
    with pytest.raises(VisitRefused) as refused:
        Visit("https://exampleville.ca", test_hosts=[]).__enter__()
    assert "made-up value" not in str(refused.value)


def test_refuses_without_the_sandbox(monkeypatch):
    # Really starts Chrome without its sandbox, on no page at all.
    monkeypatch.setattr(visit_module, "SANDBOX", False)
    with pytest.raises(VisitRefused, match="sandbox"):
        Visit("https://exampleville.ca", test_hosts=[], windowless=windowless()).__enter__()


def test_a_real_visit_without_a_window_is_refused(monkeypatch):
    def started():
        raise AssertionError("a browser was started")
    monkeypatch.setattr(visit_module, "sync_playwright", started)
    with pytest.raises(VisitRefused, match="visible window"):
        Visit("https://exampleville.ca", windowless=True).__enter__()
    assert not Visit("https://exampleville.ca").windowless  # a window unless told otherwise


def test_one_setting_brings_the_windows_back(web, monkeypatch):
    for value, without in ((None, True), ("", True), ("0", True), ("1", False)):
        monkeypatch.delenv("ICEBERG_SHOW_WINDOWS", raising=False)
        if value is not None:
            monkeypatch.setenv("ICEBERG_SHOW_WINDOWS", value)
        assert web.visit().windowless is without


def test_chrome_says_itself_whether_it_has_a_window(web):
    # Whatever the setting: what Chrome reports decides, not what was asked for.
    with web.visit(windowless=True) as visit:
        visit.page.goto("chrome://version")
        line = visit.page.locator("#command_line").inner_text()
    check_command_line(line, windowless=True)
    with pytest.raises(VisitRefused, match="without a window"):
        check_command_line(line)
    with pytest.raises(VisitRefused, match="with a window"):
        check_command_line("chrome.exe --x", windowless=True)


def test_command_line_check():
    check_command_line("chrome.exe --disable-features=ThirdPartyStoragePartitioning --x --disable-features=Translate --y")
    with pytest.raises(VisitRefused):
        check_command_line("chrome.exe --disable-features=Translate,ThirdPartyStoragePartitioning --y")
    with pytest.raises(VisitRefused):
        check_command_line("chrome.exe --no-sandbox")


def test_windows_and_downloads(web):
    web.add(TOWN, "/", f"""<iframe src="/file" style="display:none"></iframe><script>
        window.open('http://{WIDGET}:PORT/popup')</script>""")
    web.add(TOWN, "/file", "x", type="application/octet-stream",
            headers=[("Content-Disposition", "attachment; filename=x.bin")])
    web.add(WIDGET, "/popup", f'<script src="http://{LATE}:PORT/popup.js"></script>')
    web.script(LATE, "/popup.js")
    downloads = []
    with web.visit() as visit:
        visit.page.on("download", lambda d: downloads.append(d))
        visit.open(web.url())
        assert [bool(d.failure()) for d in downloads] == [True]  # Chrome itself refused the file
        assert len(visit._context.pages) == 1  # the new window is closed
    record = visit.record
    assert len(record["other_windows"]) == 1
    assert hosts_of(record) == set()  # what another window loads is not this page's traffic
    assert record["refused_downloads"] == [f"http://{TOWN}/file"]


def test_permissions_are_refused(web):
    """Always in a window: without one Chrome refuses by itself, and the test
    would not notice if the visit had stopped refusing."""
    web.add(TOWN, "/", """<script>
        window.answers = 0;
        const tell = (path) => { fetch(path); window.answers++; };
        navigator.geolocation.getCurrentPosition(() => tell('/allowed'), e => tell('/denied-' + e.code));
        navigator.mediaDevices.getUserMedia({video: true}).then(() => tell('/allowed'), e => tell('/camera-' + e.name));
        </script>""")
    with web.visit(windowless=False) as visit:
        visit.open(web.url())
        # On a busy computer Chrome's answer can take longer than the quiet time.
        visit.page.wait_for_function("window.answers === 2", timeout=15000)
        visit.settle("answers")
    paths = {r["path"] for r in visit.record["requests"]}
    assert "/denied-1" in paths and "/allowed" not in paths  # 1: permission denied
    assert any(p.startswith("/camera-") for p in paths)


# --- the second look ---

def test_chromes_own_list_shows_what_the_record_lacks(web):
    web.add(TOWN, "/", f'<script src="http://{TRACKER}:PORT/t.js"></script><script src="http://{WIDGET}:PORT/w.js"></script>')
    web.script(TRACKER, "/t.js")
    web.script(WIDGET, "/w.js")
    with web.visit() as visit:
        visit.open(web.url())
        # Pretend the listening had missed one company.
        visit.record["requests"] = [r for r in visit.record["requests"] if r["host"] != TRACKER]
    assert TRACKER in visit.record["not_explained"]
    assert WIDGET not in visit.record["not_explained"] and TOWN not in visit.record["not_explained"]
