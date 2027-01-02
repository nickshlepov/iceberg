"""Build the evidence bundle of a real website from its last capture.

Usage, from the repository root:
    python -m src.real.bundle practice-01

The format is that of the synthetic sites (src/bundle/bundle.py), field for
field, so that the arms, the prompt and the rubric stay as they are. Where a real
site differs, the difference is expressed in the present fields:

  - A visit that was not made has empty lists, and its "window" says that it was
    not made, but not why. The names of the three visits are part of the format.
  - Without a banner the arms still need a picture. It is always the same one,
    src/real/no_banner.png, with one sentence on it.
  - Without a privacy page the notice has no blocks, and its "url" says so.
  - A notice in several parts is one notice under the main page's address. Which
    part a block came from stays in the capture file (Nick's decision).

Only an up-to-date, complete capture becomes a bundle; an older one is never
used instead. Output: bundles/<time of the capture>/ in the site's folder, with
the same four files as for a synthetic site.
"""
import argparse
import hashlib
import json
import sys
from html import escape
from pathlib import Path

from src.bundle.bundle import BUNDLE_FORMAT, WINDOWS, bundle_bytes, describe_cookie, describe_host
from src.bundle.notice import number_notice
from src.bundle.page import CSS, TITLES, _banner, _notice, _state
from src.capture.capture import REPO
from src.real.banner import NEITHER, QUESTION, meaning
from src.real.capture import NotReady, folder_of, last_capture
from src.real.complete import ACCEPT, BEFORE, REJECT, VISITS, judge
from src.real.domains import OUTSIDE

# The separate, locked list for real websites (plan, question 9; step 6). Until it
# exists no bundle is built: the present list would leave trackers unexplained.
REFERENCE_FILE = REPO / "data" / "reference" / "reference_real_v1.json"
NO_BANNER_PICTURE = Path(__file__).with_name("no_banner.png")
NO_NOTICE = "No privacy page was found on this website."
# The same for every reason, so that the arms judge the banner themselves. The
# reason stands only in the capture file (Nick's decision).
NOT_MADE = ("Not made: this visit did not take place, so its lists are empty. "
            "Empty lists here do not mean the visit recorded nothing.")
# For the readable page: a heading or an introduction must not claim a click
# that did not happen.
NOT_MADE_TITLES = {REJECT: "Reject visit", ACCEPT: "Accept visit"}
VISIT_WORDS = {BEFORE: "one without a choice on the cookie banner", REJECT: "one clicking Reject", ACCEPT: "one clicking Accept"}


class BundleError(Exception):
    """The bundle cannot be built; the message says why."""


def load_reference() -> dict:
    if not REFERENCE_FILE.is_file():
        raise BundleError("the reference list for real websites does not exist yet")
    return json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))


def build_bundle(record: dict, png: bytes | None, reference: dict) -> tuple[dict, bytes]:
    """Returns the bundle and the picture that belongs to it."""
    # Judged again, so that neither an edited file nor older rules can pass.
    if not (judge(record)["whole"]["complete"] and record["verdict"]["whole"]["complete"]):
        raise BundleError("the capture is incomplete")

    banner, sheet = {"present": record["banner"]["present"]}, record["sheet"]
    if banner["present"]:
        if png is None or hashlib.sha256(png).hexdigest() != record["banner"]["screenshot_sha256"]:
            raise BundleError("the capture's banner picture is missing or has changed")
        for c in record["banner"]["controls"]:
            # A "×" whose hidden label says "Reject all" rejects, but the format has
            # room for one label only, and the arms would read a plain "×".
            if c.get("aria") and meaning(c["label"], c["aria"]) == QUESTION \
                    and meaning(c["label"]) != QUESTION and _answer(sheet, c) != NEITHER:
                raise BundleError("a close button is labelled as a choice for screen readers only; "
                                  "the bundle format cannot express this")
        banner.update(
            text=record["banner"]["text"],
            controls=[{"type": c["type"], "label": c["label"]} for c in record["banner"]["controls"]],
            screenshot={"file": "banner.png", "sha256": hashlib.sha256(png).hexdigest()},
        )
    else:
        png = NO_BANNER_PICTURE.read_bytes()

    notice = record["visits"][BEFORE]["record"]["notice"]
    main_page = sheet["notice"]["parts"][0]["address"] if sheet["notice"]["present"] else NO_NOTICE
    return {
        "bundle_format": BUNDLE_FORMAT,
        "site": record["site"],
        "source": {k: record[k] for k in ("captured_at", "harness_version", "browser")},
        "notice": {"url": main_page, "blocks": number_notice(notice["blocks"])},
        "banner": banner,
        "states": {name: _visit(name, record["visits"][name], reference) for name in VISITS},
    }, png


def _answer(sheet: dict, control: dict) -> str:
    return meaning(control["label"], control.get("aria", ""), sheet["banner"]["answers"])


def _visit(name: str, entry: dict, reference: dict) -> dict:
    if "not_made" in entry:
        return {"window": NOT_MADE, "cookies": [], "third_parties": [], "third_party_requests": []}
    seen = entry["record"]
    if name != BEFORE and seen["choice"]["state"] != name:
        raise BundleError(f"{name}: the choice was not verified")
    # As for synthetic sites: after a choice, only what was requested after the
    # click. A confirmed second domain of the municipality is no third party.
    requests = [r for r in seen["requests"]
                if r["domain"] == OUTSIDE and (name == BEFORE or r["phase"] == "after_click")]
    return {
        "window": WINDOWS[name],
        "cookies": [{**{k: c[k] for k in ("name", "domain", "path", "expires_in_days")},
                     "description": describe_cookie(c["name"], reference)} for c in seen["cookies"]],
        "third_parties": [{"host": h, "description": describe_host(h, reference)}
                          for h in sorted({r["host"] for r in requests})],
        "third_party_requests": [{k: r[k] for k in ("host", "path", "resource_type")} for r in requests],
    }


# --- the readable page, for a person who checks ---

def render_page(bundle: dict, png: bytes, digest: str, not_made: list[str]) -> str:
    """Like the page of a synthetic site, from the same pieces. Only the sentences
    that would be untrue for a visit that was not made are different."""
    src, notice = bundle["source"], bundle["notice"]
    states = "\n".join(
        f"\n<h2>{NOT_MADE_TITLES[name]}</h2>\n<p class='window'>{escape(state['window'])}</p>" if name in not_made else _state(name, state)
        for name, state in bundle["states"].items())
    made = [VISIT_WORDS[name] for name in VISITS if name not in not_made]
    visits = f"{'This visit was' if len(made) == 1 else 'These visits were'} made: {', '.join(made)}."
    if notice["blocks"]:
        text = (f"<p class='window'>The text of <code>{escape(notice['url'])}</code>. Headings are kept; every sentence has a "
                f"number (S1, S2, …) so it can be referred to exactly.</p>\n<div class='notice'>\n{_notice(notice)}\n</div>")
    else:
        text = f"<p>{escape(notice['url'])}</p>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Evidence bundle · {escape(bundle['site'])}</title>
<style>{CSS}</style>
</head>
<body>
<h1>Evidence bundle · {escape(bundle['site'])}</h1>
<p class="meta">Captured {escape(src['captured_at'])} with {escape(src['browser'])}
(harness {escape(src['harness_version'])}, bundle format {escape(bundle['bundle_format'])}).</p>

<p>This page shows what was recorded when this website was visited, each time in a fresh, empty
browser. {visits} It states what was observed,
and what the companies involved say about their own cookies and services. It does not weigh any of it.</p>

<h2>Privacy notice</h2>
{text}

<h2>Cookie banner, first screen</h2>
{_banner(bundle['banner'], png)}
{states}

<h2>About this page</h2>
<p class="meta">The file <code>bundle.json</code> holds the same facts. Its SHA-256 fingerprint is
<code>{digest}</code>.</p>
</body>
</html>
"""


def write_bundle(bundle: dict, png: bytes, out_dir: Path, not_made: list[str]) -> str:
    """The same four files as for a synthetic site. Returns the fingerprint."""
    out_dir.mkdir(parents=True, exist_ok=True)
    data = bundle_bytes(bundle)
    digest = hashlib.sha256(data).hexdigest()
    (out_dir / "banner.png").write_bytes(png)
    (out_dir / "bundle.json").write_bytes(data)
    (out_dir / "bundle.sha256").write_bytes(f"{digest}  bundle.json\n".encode())
    (out_dir / "bundle.html").write_bytes(render_page(bundle, png, digest, not_made).encode("utf-8"))
    return digest


def build(folder: Path, reference: dict | None = None, test: bool = False) -> tuple[Path, str]:
    """From the last capture, whatever it is. test: only for tests and trials on
    local pages; a capture of such pages can never pass as one of a real website."""
    last = last_capture(folder)
    if last is None:
        raise BundleError("there is no capture of this site")
    path, record = last
    if record["test"] != test:
        raise BundleError("this is a trial capture of local pages" if record["test"] else "this is a real capture")
    shot = path.with_name((record["banner"] or {}).get("screenshot_file") or "none")
    bundle, png = build_bundle(record, shot.read_bytes() if shot.is_file() else None,
                               reference if reference is not None else load_reference())
    out_dir = folder / "bundles" / path.stem
    return out_dir, write_bundle(bundle, png, out_dir, [n for n in VISITS if "not_made" in record["visits"][n]])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build the evidence bundle of a real website from its last capture.")
    parser.add_argument("site", help="its name, e.g. practice-01")
    site = parser.parse_args(argv).site
    try:
        out_dir, digest = build(folder_of(site))
    except (BundleError, NotReady) as e:
        print(f"{site}  ·  REFUSED: {e}")
        return 1
    print(f"{site}  ·  bundle of capture {out_dir.name}  ·  sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
