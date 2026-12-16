"""Capture one synthetic site in three states, with no real traffic.

Usage, from the repository root:
    python -m src.capture.capture dev-01
    python -m src.capture.capture dev-01 --save-expected   # also refresh the test baseline

For each state the harness starts a fresh, empty browser, so the states never
share cookies:
    before_choice  load the start page, wait, record; also the banner's
                   first screen (text, controls, screenshot), never clicked
    after_reject   load, press the Reject path, open a second page, record
    after_accept   load, press the Accept path, open a second page, record
A fourth fresh browser opens the privacy notice and records only its text.

Synthetic sites only. Requests the page makes to third parties are answered
by the stand-ins in data/synthetic/stubs/, so the same site always gives the
same evidence. A page request with no stand-in is blocked and makes the
capture invalid, because the evidence would then be incomplete.

Outside traffic is refused: the browser can reach only 127.0.0.1, and any
other connection it attempts on its own goes to a local proxy that refuses it
and writes it down. Those refused attempts are listed in the capture file for
the record; they do not affect validity.

Output: runs/captures/<site>/<UTC time>.json and <UTC time>-banner.png
"""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from src.capture.refusing_proxy import RefusingProxy
from src.capture.site_server import SiteServer

HARNESS_VERSION = "0.2.0"  # 0.2.0: adds banner first screen and notice text
REPO = Path(__file__).resolve().parents[2]
SYNTHETIC = REPO / "data" / "synthetic"
OUT_DIR = REPO / "runs" / "captures"
EXPECTED_DIR = SYNTHETIC / "expected"  # baselines for tests/test_capture.py

SETTLE_SECONDS = 1.5  # how long to let scripts run after each step
STATES = ["before_choice", "after_reject", "after_accept"]

# Turn off the browser's own background services (updates, sync, safe browsing
# lookups...), so that only the page decides what is requested.
BROWSER_ARGS = [
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--disable-default-apps",
    "--disable-client-side-phishing-detection",
    "--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication",
    "--no-first-run",
    "--no-default-browser-check",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
]


def sha256_of(paths: list[Path]) -> str:
    """One fingerprint for a set of files, so a capture records exactly which
    version of the site, stubs and click paths it used."""
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(str(p.relative_to(REPO)).replace("\\", "/").encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def files_in(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file()]


def open_browser(pw, proxy, stubs):
    """Start a fresh, empty browser whose outside requests are answered by the
    stand-ins. Returns the browser, its context, a page and the request log."""
    # The refusing proxy is set as a browser flag, not through Playwright's proxy option:
    # that option also routes 127.0.0.1 through the proxy, which would refuse
    # the site itself.
    browser = pw.chromium.launch(
        executable_path=os.environ.get("ICEBERG_BROWSER") or None,
        args=BROWSER_ARGS + [f"--proxy-server={proxy.address}"],
    )
    context = browser.new_context()
    page = context.new_page()
    log = {"phase": "before_click", "requests": [], "blocked": []}

    def route(r):
        parts = urlsplit(r.request.url)
        host = parts.hostname or ""
        if host == "127.0.0.1":
            return r.continue_()  # the site itself
        entry = {
            "host": host,
            "path": parts.path,
            "resource_type": r.request.resource_type,
            "phase": log["phase"],
        }
        stub = stubs.get(host)
        if stub is None:
            entry["answered_by"] = "blocked"
            log["blocked"].append(host)
            log["requests"].append(entry)
            return r.abort()
        entry["answered_by"] = stub["file"]
        log["requests"].append(entry)
        body = (SYNTHETIC / "stubs" / stub["file"]).read_text(encoding="utf-8")
        # Optional response headers, for vendors that set their cookies with a
        # Set-Cookie header on their own domain rather than from script.
        extra = {"headers": stub["headers"]} if "headers" in stub else {}
        return r.fulfill(status=200, body=body, content_type=stub["type"], **extra)

    context.route("**/*", route)
    return browser, context, page, log


# Runs in the page. Lists the banner's visible controls in page order. The type
# comes from the HTML element, not from how it looks: <button> and button-role
# elements are buttons, <a href> and link-role elements are links, form inputs
# keep their own type (checkbox, radio...), and any other clickable element is
# "text". Controls inside a control already listed are skipped.
BANNER_CONTROLS_JS = """
(banner) => {
  const visible = (el) => el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
  const clean = (s) => (s || "").replace(/\\s+/g, " ").trim();
  const typeOf = (el) => {
    const tag = el.tagName, role = el.getAttribute("role");
    if (tag === "BUTTON" || role === "button") return "button";
    if (tag === "INPUT") {
      const t = (el.getAttribute("type") || "text").toLowerCase();
      if (["button", "submit", "reset"].includes(t)) return "button";
      if (t === "hidden") return null;
      return t === "text" ? "text field" : t;
    }
    if (tag === "SELECT") return "select";
    if (tag === "TEXTAREA") return "text field";
    if ((tag === "A" && el.hasAttribute("href")) || role === "link") return "link";
    const pointer = getComputedStyle(el).cursor === "pointer";
    const parentPointer = el.parentElement && getComputedStyle(el.parentElement).cursor === "pointer";
    if (el.hasAttribute("onclick") || el.tabIndex >= 0 || (pointer && !parentPointer)) return "text";
    return null;
  };
  const labelOf = (el) => {
    if (el.tagName === "INPUT" && ["button", "submit", "reset"].includes(el.type)) return clean(el.value);
    if (el.labels && el.labels.length) return clean(el.labels[0].innerText);
    return clean(el.innerText) || clean(el.getAttribute("aria-label"));
  };
  const found = [];
  for (const el of banner.querySelectorAll("*")) {
    if (!visible(el) || found.some((f) => f.el.contains(el))) continue;
    const type = typeOf(el);
    if (type) found.push({el, type, label: labelOf(el)});
  }
  return found.map(({type, label}) => ({type, label}));
}
"""

# Runs in the page. The notice as blocks in page order: the innermost visible
# headings, paragraphs, list items and table cells inside <main> (or <body>
# if there is no <main>), so header, navigation, footer and banner stay out.
NOTICE_BLOCKS_JS = """
() => {
  const BLOCK = "h1,h2,h3,h4,h5,h6,p,li,dt,dd,th,td,blockquote,pre,caption";
  const root = document.querySelector("main") || document.body;
  const kind = (el) => /^H[1-6]$/.test(el.tagName) ? "heading" : el.tagName === "LI" ? "list_item" : "paragraph";
  const blocks = [...root.querySelectorAll(BLOCK)]
    .filter((el) => !el.querySelector(BLOCK) && el.checkVisibility())
    .map((el) => ({
      kind: kind(el),
      level: kind(el) === "heading" ? Number(el.tagName[1]) : null,
      text: el.innerText.replace(/\\s+/g, " ").trim(),
    }))
    .filter((b) => b.text);
  return {root: root.tagName.toLowerCase(), blocks};
}
"""


def capture_banner(page, selector):
    """The banner's first screen: visible text, controls and a screenshot."""
    banner = page.locator(selector)
    if banner.count() == 0 or not banner.first.is_visible():
        return {"present": False}
    banner = banner.first
    png = banner.screenshot(animations="disabled")
    return {
        "present": True,
        "text": "\n".join(
            " ".join(line.split()) for line in banner.inner_text().splitlines() if line.strip()
        ),
        "controls": banner.evaluate(BANNER_CONTROLS_JS),
        "screenshot_sha256": hashlib.sha256(png).hexdigest(),
        "screenshot_png": png,  # bytes; run() writes them next to the capture file
    }


def capture_notice(pw, site_server, proxy, stubs, clickpath):
    """Open the privacy notice in its own fresh browser and return its text.
    A separate visit, so opening the notice adds nothing to any state's
    evidence; its requests are routed as usual but not recorded."""
    browser, _, page, _ = open_browser(pw, proxy, stubs)
    try:
        page.goto(site_server.base_url + clickpath["notice"])
        page.wait_for_timeout(SETTLE_SECONDS * 1000)
        found = page.evaluate(NOTICE_BLOCKS_JS)
    finally:
        browser.close()
    return {"url": clickpath["notice"], **found}


def capture_state(pw, state, site_server, proxy, stubs, clickpath):
    """Run one state in a fresh browser and return what was observed."""
    browser, context, page, log = open_browser(pw, proxy, stubs)
    banner = None

    # try/finally so the browser closes even if a click or page load fails.
    try:
        page.goto(site_server.base_url + clickpath["start"])
        page.wait_for_timeout(SETTLE_SECONDS * 1000)

        if state == "before_choice":
            # Only read and photographed, never clicked: it adds no requests.
            banner = capture_banner(page, clickpath["banner"])
        else:
            action = "reject" if state == "after_reject" else "accept"
            log["phase"] = "after_click"
            for selector in clickpath[action]:
                page.click(selector, timeout=5000)
                page.wait_for_timeout(300)
            page.wait_for_timeout(SETTLE_SECONDS * 1000)
            # A second page shows whether tracking continues after the choice.
            page.goto(site_server.base_url + clickpath.get("followup", "privacy.html"))
            page.wait_for_timeout(SETTLE_SECONDS * 1000)

        now = time.time()
        cookies = [
            {
                "name": c["name"],
                "domain": c["domain"],
                "path": c["path"],
                "expires_in_days": (
                    None if c["expires"] in (-1, None) else round((c["expires"] - now) / 86400, 1)
                ),
            }
            for c in context.cookies()
        ]
        browser_version = browser.version
    finally:
        browser.close()

    requests = log["requests"]
    if state != "before_choice":
        # R5 and after-Accept evidence: only requests made after the click.
        requests = [r for r in requests if r["phase"] == "after_click"]

    return {
        "state": state,
        "cookies": sorted(cookies, key=lambda c: c["name"]),
        "requests": requests,
        # Whole visit on purpose: any missing stand-in makes the evidence incomplete; requests are trimmed to after the click.
        "blocked_hosts": sorted(set(log["blocked"])),
    }, banner, browser_version


def site_paths(site_id: str, site_dir: Path | None = None, clickpath_file: Path | None = None):
    """Where a site and its clickpath are: by default under data/synthetic/,
    or the folders given (for example a generated site elsewhere)."""
    return (
        Path(site_dir) if site_dir else SYNTHETIC / "sites" / site_id,
        Path(clickpath_file) if clickpath_file else SYNTHETIC / "clickpaths" / f"{site_id}.json",
    )


def fingerprints(site_id: str, site_dir: Path | None = None, clickpath_file: Path | None = None) -> dict:
    """Fingerprints of the files a capture of this site depends on. Stored in
    each capture; the bundle builder compares them with the current files to
    refuse a capture that is out of date. Taken of the folders actually used."""
    site_dir, clickpath_file = site_paths(site_id, site_dir, clickpath_file)
    return {
        "site": _sha256_rel(files_in(site_dir), site_dir),
        "stubs": sha256_of(files_in(SYNTHETIC / "stubs")),
        "clickpath": _sha256_rel([clickpath_file], clickpath_file.parent),
    }


def _sha256_rel(paths: list[Path], base: Path) -> str:
    """sha256_of for files that may lie outside the repository: the same
    result as before for files inside it, otherwise names relative to base."""
    try:
        return sha256_of(paths)
    except ValueError:  # outside the repository
        h = hashlib.sha256()
        for p in sorted(paths):
            h.update(str(p.relative_to(base)).replace("\\", "/").encode())
            h.update(p.read_bytes())
        return h.hexdigest()


def capture_site(site_id: str, site_dir: Path | None = None, clickpath_file: Path | None = None) -> dict:
    """Capture all states of one site and return the record, without writing it.
    Kept separate from run() so the regression test can capture without
    leaving files in runs/captures/. The banner screenshot is kept in memory
    as bytes under record["banner"]["screenshot_png"].

    site_dir and clickpath_file are optional: left out, the site is taken from
    data/synthetic/ as always; given, a site elsewhere (such as a generated
    one) is captured with the same stubs and rules."""
    given_dir = site_dir is not None
    site_dir, clickpath_file = site_paths(site_id, site_dir, clickpath_file)
    stubs_file = SYNTHETIC / "stubs" / "stubs.json"
    if not site_dir.is_dir() or not clickpath_file.is_file():
        sys.exit(f"Unknown site '{site_id}': need {site_dir} and {clickpath_file}")

    clickpath = json.loads(clickpath_file.read_text(encoding="utf-8"))
    missing = [k for k in ("start", "accept", "reject", "notice", "banner") if k not in clickpath]
    if missing:
        sys.exit(f"{clickpath_file} lacks {missing}")
    stubs = json.loads(stubs_file.read_text(encoding="utf-8"))

    states, banner, browser_version = [], None, None
    with SiteServer(site_dir) as server, RefusingProxy() as proxy, sync_playwright() as pw:
        for state in STATES:
            result, state_banner, browser_version = capture_state(
                pw, state, server, proxy, stubs, clickpath
            )
            states.append(result)
            banner = banner or state_banner
        notice = capture_notice(pw, server, proxy, stubs, clickpath)
        proxy_attempts = sorted(set(proxy.attempts))

    problems = []
    for s in states:
        if s["blocked_hosts"]:
            problems.append(f"{s['state']}: page requests with no stand-in: {s['blocked_hosts']}")

    record = {
        "site": site_id,
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "harness_version": HARNESS_VERSION,
        "browser": browser_version,
        "fingerprints": fingerprints(site_id, site_dir, clickpath_file),
        "valid": not problems,
        "problems": problems,
        "refused_attempts": proxy_attempts,
        "states": states,
        "banner": banner,
        "notice": notice,
    }
    if given_dir:
        # Where the site was taken from, so the bundle builder can check the
        # capture against the same folders. Not copied into the bundle.
        record["site_paths"] = {"site": _where(site_dir), "clickpath": _where(clickpath_file)}
    return record


def _where(path: Path) -> str:
    """Repo-relative path if inside the repository, else the full path."""
    path = Path(path).resolve()
    return path.relative_to(REPO).as_posix() if path.is_relative_to(REPO) else str(path)


def run(site_id: str, site_dir: Path | None = None, clickpath_file: Path | None = None) -> Path:
    """Capture one site and write the record to runs/captures/<site>/, with
    the banner screenshot next to it as <stamp>-banner.png."""
    record = capture_site(site_id, site_dir, clickpath_file)
    OUT_DIR.joinpath(site_id).mkdir(parents=True, exist_ok=True)
    stamp = record["captured_at"].replace(":", "").replace("+0000", "Z")
    out = OUT_DIR / site_id / f"{stamp}.json"
    png = record["banner"].pop("screenshot_png", None)
    if png is not None:
        shot = out.with_name(f"{stamp}-banner.png")
        shot.write_bytes(png)
        record["banner"]["screenshot_file"] = shot.name
    out.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return out


def facts_of(record: dict) -> dict:
    """The banner's controls ("type: label", in page order) and, per state,
    the sorted cookie names and sorted third-party hosts.
    Used both to save expected files and by the regression test, so the two
    always derive the facts the same way. Hosts come from "requests", which
    for after_reject and after_accept holds only requests after the click."""
    banner = record.get("banner") or {}
    return {
        "banner_controls": [f"{c['type']}: {c['label']}" for c in banner.get("controls", [])],
        "states": {
            s["state"]: {
                "cookies": sorted(c["name"] for c in s["cookies"]),
                "hosts": sorted({r["host"] for r in s["requests"]}),
            }
            for s in record["states"]
        },
    }


def save_expected(record: dict) -> Path:
    """Write data/synthetic/expected/<site>.json from a capture record."""
    path = EXPECTED_DIR / f"{record['site']}.json"
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)
    data = {"site": record["site"], **facts_of(record)}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def summarize(path: Path) -> None:
    rec = json.loads(path.read_text(encoding="utf-8"))
    print(f"\n{rec['site']}  ·  {'VALID' if rec['valid'] else 'INVALID'}  ·  {path.relative_to(REPO)}")
    print(f"  {'banner':<14} controls: {facts_of(rec)['banner_controls']}")
    print(f"  {'notice':<14} {len(rec['notice']['blocks'])} blocks from <{rec['notice']['root']}>")
    for s in rec["states"]:
        hosts = sorted({r["host"] for r in s["requests"]})
        print(f"  {s['state']:<14} cookies: {[c['name'] for c in s['cookies']]}")
        print(f"  {'':<14} third parties: {hosts}")
    for p in rec["problems"]:
        print(f"  PROBLEM: {p}")
    if rec["refused_attempts"]:
        print(f"  (refused, for the record: {rec['refused_attempts']})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Capture synthetic sites.")
    parser.add_argument("sites", nargs="+", help="site ids, e.g. dev-01 dev-02")
    parser.add_argument(
        "--save-expected",
        action="store_true",
        help="also write data/synthetic/expected/<site>.json for the regression test",
    )
    parser.add_argument(
        "--generated",
        action="store_true",
        help="take each site from runs/generated/<site>/ (site/ and clickpath.json) instead of data/synthetic/",
    )
    args = parser.parse_args()
    if args.generated and args.save_expected:
        # Expected files are committed; facts about generated (private) sites stay out of them.
        parser.error("--generated cannot be used with --save-expected")
    exit_code = 0
    for site in args.sites:
        gen = REPO / "runs" / "generated" / site
        out = run(site, gen / "site", gen / "clickpath.json") if args.generated else run(site)
        summarize(out)
        record = json.loads(out.read_text(encoding="utf-8"))
        if not record["valid"]:
            exit_code = 1
            if args.save_expected:
                # An incomplete capture must never become the baseline.
                print(f"  NOT saving expected file for {site}: capture is invalid")
        elif args.save_expected:
            print(f"  expected file: {save_expected(record).relative_to(REPO)}")
    sys.exit(exit_code)
