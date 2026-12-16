"""Build the evidence bundle for a synthetic site from its latest capture.

Usage, from the repository root:
    python -m src.bundle.bundle dev-01 dev-02

The bundle is everything an analyst may see about one site: the arms, the
rule-based baseline and the second labeller all receive the same one. It holds
facts from the capture plus neutral descriptions from the reference list
(data/reference/reference.json); no labels, no source code, no click paths.

Refuses to build if the latest capture is invalid, or if the site, stubs or
click path have changed since it was made: the bundle would then describe a
site that no longer exists. It never falls back to an older capture.

Output, in runs/bundles/<site>/:
    bundle.json     the bundle
    banner.png      the banner screenshot (its hash is inside bundle.json)
    bundle.sha256   the bundle's fingerprint: SHA-256 of bundle.json
    bundle.html     the same bundle as a readable page for the second labeller
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from src.capture.capture import HARNESS_VERSION, OUT_DIR, REPO, fingerprints
from src.bundle.notice import number_notice
from src.bundle.page import render_page

BUNDLE_FORMAT = "0.1.0"
BUNDLES_DIR = REPO / "runs" / "bundles"
REFERENCE_FILE = REPO / "data" / "reference" / "reference.json"
# For a cookie or domain not on the reference list. Deliberately bare: it must
# not suggest that anything is either wrong or fine.
NO_DESCRIPTION = "No description available"

# What each state's evidence covers, in plain words (plan: capture windows).
WINDOWS = {
    "before_choice": "From loading the start page until just before a choice is made: "
    "requests sent in that time, and cookies present at that moment.",
    "after_reject": "After clicking Reject and opening a second page: requests sent after "
    "the click, and cookies present at the end.",
    "after_accept": "After clicking Accept and opening a second page: requests sent after "
    "the click, and cookies present at the end.",
}


class BundleError(Exception):
    """The bundle cannot be built; the message says why."""


def load_reference() -> dict:
    return json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))


def describe_cookie(name: str, reference: dict):
    """Reference entry for a cookie name (exact match first, then prefix), or NO_DESCRIPTION."""
    for entry in reference["cookies"]:
        if entry["match"] == name:
            return _public(entry)
    for entry in reference["cookies"]:
        if entry["match"].endswith("*") and name.startswith(entry["match"][:-1]):
            return _public(entry)
    return NO_DESCRIPTION


def describe_host(host: str, reference: dict):
    """Reference entry for a host (the domain itself or a subdomain), or NO_DESCRIPTION."""
    for entry in reference["domains"]:
        if host == entry["match"] or host.endswith("." + entry["match"]):
            return _public(entry)
    return NO_DESCRIPTION


def _public(entry: dict) -> dict:
    return {k: entry[k] for k in ("run_by", "service", "says", "sources")}


def latest_capture(site_id: str) -> tuple[dict, bytes | None]:
    """The newest capture of a site and its banner screenshot. Capture files
    are named by UTC time, so the last name in sort order is the newest."""
    captures = sorted((OUT_DIR / site_id).glob("*.json"))
    if not captures:
        raise BundleError(f"no capture found for {site_id}; run the capture first")
    path = captures[-1]
    record = json.loads(path.read_text(encoding="utf-8"))
    record["_file"] = path.name
    png = None
    shot = (record.get("banner") or {}).get("screenshot_file")
    if shot:
        png = (path.parent / shot).read_bytes()
    return record, png


def check_usable(record: dict, site_id: str) -> None:
    """Raise BundleError if this capture must not become a bundle."""
    name = record.get("_file", "the capture")
    if not record.get("valid"):
        raise BundleError(f"{name} is invalid: {'; '.join(record.get('problems', []))}")
    if "notice" not in record or "banner" not in record:
        raise BundleError(
            f"{name} was made by harness {record.get('harness_version')}, before the notice "
            f"and banner were captured (needs {HARNESS_VERSION}); capture the site again"
        )
    # A site captured from other folders (a generated site) is checked against
    # those folders; a data/synthetic site, as always, against its own.
    where = record.get("site_paths")
    if where:
        site_dir, clickpath = REPO / where["site"], REPO / where["clickpath"]  # a full path stays as it is
        if not site_dir.is_dir() or not clickpath.is_file():
            raise BundleError(f"{name} was made from {where['site']}, which no longer exists")
        current = fingerprints(site_id, site_dir, clickpath)
    else:
        current = fingerprints(site_id)
    changed = [k for k in current if record["fingerprints"].get(k) != current[k]]
    if changed:
        raise BundleError(f"{name} is out of date: {', '.join(changed)} changed since; capture the site again")


def build_bundle(record: dict, png: bytes | None, reference: dict) -> dict:
    """Turn a capture record into the bundle. Raises BundleError if unusable."""
    site_id = record["site"]
    check_usable(record, site_id)

    banner = record["banner"]
    bundle_banner = {"present": banner.get("present", False)}
    if bundle_banner["present"]:
        if png is None:
            raise BundleError("the capture's banner screenshot is missing")
        bundle_banner.update(
            text=banner["text"],
            controls=banner["controls"],
            screenshot={"file": "banner.png", "sha256": hashlib.sha256(png).hexdigest()},
        )

    states = {}
    for s in record["states"]:
        hosts = sorted({r["host"] for r in s["requests"]})
        states[s["state"]] = {
            "window": WINDOWS[s["state"]],
            "cookies": [
                {**{k: c[k] for k in ("name", "domain", "path", "expires_in_days")},
                 "description": describe_cookie(c["name"], reference)}
                for c in s["cookies"]
            ],
            "third_parties": [
                {"host": h, "description": describe_host(h, reference)} for h in hosts
            ],
            # Internal harness fields (which stand-in answered, click phase) stay out.
            "third_party_requests": [
                {k: r[k] for k in ("host", "path", "resource_type")} for r in s["requests"]
            ],
        }

    # No build time in here: the same capture always gives the same bundle
    # and the same fingerprint.
    return {
        "bundle_format": BUNDLE_FORMAT,
        "site": site_id,
        "source": {k: record[k] for k in ("captured_at", "harness_version", "browser")},
        "notice": {
            "url": record["notice"]["url"],
            "blocks": number_notice(record["notice"]["blocks"]),
        },
        "banner": bundle_banner,
        "states": states,
    }


def bundle_bytes(bundle: dict) -> bytes:
    """The exact bytes of bundle.json, which the fingerprint is taken over."""
    return (json.dumps(bundle, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def write_bundle(bundle: dict, png: bytes | None, out_dir: Path) -> str:
    """Write the bundle's four files to out_dir and return its fingerprint."""
    out_dir.mkdir(parents=True, exist_ok=True)
    data = bundle_bytes(bundle)
    digest = hashlib.sha256(data).hexdigest()
    shot = out_dir / "banner.png"
    if png is not None:
        shot.write_bytes(png)
    elif shot.exists():
        shot.unlink()  # a stale screenshot from an earlier bundle must not stay
    (out_dir / "bundle.json").write_bytes(data)
    (out_dir / "bundle.sha256").write_bytes(f"{digest}  bundle.json\n".encode())
    (out_dir / "bundle.html").write_bytes(render_page(bundle, png, digest).encode("utf-8"))
    return digest


def build(site_id: str) -> tuple[Path, str]:
    record, png = latest_capture(site_id)
    bundle = build_bundle(record, png, load_reference())
    out_dir = BUNDLES_DIR / site_id
    return out_dir, write_bundle(bundle, png, out_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build evidence bundles from the latest captures.")
    parser.add_argument("sites", nargs="+", help="site ids, e.g. dev-01 dev-02")
    args = parser.parse_args()
    exit_code = 0
    for site in args.sites:
        try:
            out_dir, digest = build(site)
            print(f"{site}  ·  {out_dir.relative_to(REPO)}  ·  sha256 {digest}")
        except BundleError as e:
            print(f"{site}  ·  REFUSED: {e}")
            exit_code = 1
    sys.exit(exit_code)
