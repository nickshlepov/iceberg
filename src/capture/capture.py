"""Capture one synthetic site in three states, with no real traffic.

Usage, from the repository root:
    python -m src.capture.capture dev-01
    python -m src.capture.capture dev-01 --save-expected   # also refresh the test baseline

For each state the harness starts a fresh, empty browser, so the states never
share cookies:
    before_choice  load the start page, wait, record
    after_reject   load, press the Reject path, open a second page, record
    after_accept   load, press the Accept path, open a second page, record

Synthetic sites only. Requests the page makes to third parties are answered
by the stand-ins in data/synthetic/stubs/, so the same site always gives the
same evidence. A page request with no stand-in is blocked and makes the
capture invalid, because the evidence would then be incomplete.

Outside traffic is refused: the browser can reach only 127.0.0.1, and any
other connection it attempts on its own goes to a local proxy that refuses it
and writes it down. Those refused attempts are listed in the capture file for
the record; they do not affect validity.

Output: runs/captures/<site>/<UTC time>.json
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

HARNESS_VERSION = "0.1.0"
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


def capture_state(pw, state, site_server, proxy, stubs, clickpath):
    """Run one state in a fresh browser and return what was observed."""
    # The refusing proxy is set as a browser flag, not through Playwright's proxy option:
    # that option also routes 127.0.0.1 through the proxy, which would refuse
    # the site itself.
    browser = pw.chromium.launch(
        executable_path=os.environ.get("ICEBERG_BROWSER") or None,
        args=BROWSER_ARGS + [f"--proxy-server={proxy.address}"],
    )
    context = browser.new_context()
    page = context.new_page()

    phase = {"now": "before_click"}
    requests, blocked = [], []

    def route(r):
        parts = urlsplit(r.request.url)
        host = parts.hostname or ""
        if host == "127.0.0.1":
            return r.continue_()  # the site itself
        entry = {
            "host": host,
            "path": parts.path,
            "resource_type": r.request.resource_type,
            "phase": phase["now"],
        }
        stub = stubs.get(host)
        if stub is None:
            entry["answered_by"] = "blocked"
            blocked.append(host)
            requests.append(entry)
            return r.abort()
        entry["answered_by"] = stub["file"]
        requests.append(entry)
        body = (SYNTHETIC / "stubs" / stub["file"]).read_text(encoding="utf-8")
        return r.fulfill(status=200, body=body, content_type=stub["type"])

    context.route("**/*", route)

    # try/finally so the browser closes even if a click or page load fails.
    try:
        page.goto(site_server.base_url + clickpath["start"])
        page.wait_for_timeout(SETTLE_SECONDS * 1000)

        if state != "before_choice":
            action = "reject" if state == "after_reject" else "accept"
            phase["now"] = "after_click"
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

    if state != "before_choice":
        # R5 and after-Accept evidence: only requests made after the click.
        requests = [r for r in requests if r["phase"] == "after_click"]

    return {
        "state": state,
        "cookies": sorted(cookies, key=lambda c: c["name"]),
        "requests": requests,
        # Whole visit on purpose: any missing stand-in makes the evidence incomplete; requests are trimmed to after the click.
        "blocked_hosts": sorted(set(blocked)),
    }, browser_version


def capture_site(site_id: str) -> dict:
    """Capture all states of one site and return the record, without writing it.
    Kept separate from run() so the regression test can capture without
    leaving files in runs/captures/."""
    site_dir = SYNTHETIC / "sites" / site_id
    clickpath_file = SYNTHETIC / "clickpaths" / f"{site_id}.json"
    stubs_file = SYNTHETIC / "stubs" / "stubs.json"
    if not site_dir.is_dir() or not clickpath_file.is_file():
        sys.exit(f"Unknown site '{site_id}': need {site_dir} and {clickpath_file}")

    clickpath = json.loads(clickpath_file.read_text(encoding="utf-8"))
    stubs = json.loads(stubs_file.read_text(encoding="utf-8"))

    states, browser_version = [], None
    with SiteServer(site_dir) as server, RefusingProxy() as proxy, sync_playwright() as pw:
        for state in STATES:
            result, browser_version = capture_state(pw, state, server, proxy, stubs, clickpath)
            states.append(result)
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
        "fingerprints": {
            "site": sha256_of(files_in(site_dir)),
            "stubs": sha256_of(files_in(SYNTHETIC / "stubs")),
            "clickpath": sha256_of([clickpath_file]),
        },
        "valid": not problems,
        "problems": problems,
        "refused_attempts": proxy_attempts,
        "states": states,
    }
    return record


def run(site_id: str) -> Path:
    """Capture one site and write the record to runs/captures/<site>/."""
    record = capture_site(site_id)
    OUT_DIR.joinpath(site_id).mkdir(parents=True, exist_ok=True)
    stamp = record["captured_at"].replace(":", "").replace("+0000", "Z")
    out = OUT_DIR / site_id / f"{stamp}.json"
    out.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return out


def facts_of(record: dict) -> dict:
    """Per state, the sorted cookie names and sorted third-party hosts.
    Used both to save expected files and by the regression test, so the two
    always derive the facts the same way. Hosts come from "requests", which
    for after_reject and after_accept holds only requests after the click."""
    return {
        s["state"]: {
            "cookies": sorted(c["name"] for c in s["cookies"]),
            "hosts": sorted({r["host"] for r in s["requests"]}),
        }
        for s in record["states"]
    }


def save_expected(record: dict) -> Path:
    """Write data/synthetic/expected/<site>.json from a capture record."""
    path = EXPECTED_DIR / f"{record['site']}.json"
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)
    data = {"site": record["site"], "states": facts_of(record)}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def summarize(path: Path) -> None:
    rec = json.loads(path.read_text(encoding="utf-8"))
    print(f"\n{rec['site']}  ·  {'VALID' if rec['valid'] else 'INVALID'}  ·  {path.relative_to(REPO)}")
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
    args = parser.parse_args()
    exit_code = 0
    for site in args.sites:
        out = run(site)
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
