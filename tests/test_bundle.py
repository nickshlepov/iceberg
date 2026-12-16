"""Tests for the evidence bundle (src/bundle/).

Bundles are built from a fresh in-memory capture into a temporary folder, so
running the tests never touches runs/.
"""
import copy
import hashlib
import json
import re
from pathlib import Path

import pytest

from src.bundle.bundle import (
    NO_DESCRIPTION,
    REFERENCE_FILE,
    WINDOWS,
    BundleError,
    build_bundle,
    bundle_bytes,
    load_reference,
    write_bundle,
)

SITES = ["dev-01", "dev-02"]
BUNDLE_SRC = Path(__file__).resolve().parents[1] / "src" / "bundle"

# Judgement words that must never describe a cookie or domain: the user's list
# plus "tracking" from the plan.
VERDICT_WORDS = ["essential", "necessary", "harmless", "problem", "violation", "compliant", "tracking"]


@pytest.fixture(scope="module", params=SITES)
def built(request, captured, tmp_path_factory):
    """(bundle, folder it was written to, fingerprint) for one site."""
    record = captured(request.param)
    png = record["banner"].get("screenshot_png")
    bundle = build_bundle(record, png, load_reference())
    out = tmp_path_factory.mktemp(request.param)
    digest = write_bundle(bundle, png, out)
    return bundle, out, digest


def test_bundle_builds(built):
    bundle, out, digest = built
    for name in ("bundle.json", "banner.png", "bundle.sha256", "bundle.html"):
        assert (out / name).is_file(), f"{name} not written"
    data = (out / "bundle.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    assert (out / "bundle.sha256").read_text().split()[0] == digest
    assert json.loads(data) == bundle
    # Same capture, same bundle: nothing time-dependent is added when building.
    assert bundle_bytes(bundle) == data
    png = (out / "banner.png").read_bytes()
    assert hashlib.sha256(png).hexdigest() == bundle["banner"]["screenshot"]["sha256"]


def test_every_cookie_and_host_is_described(built):
    bundle = built[0]
    undescribed = []
    for name, state in bundle["states"].items():
        items = [("cookie", c["name"], c["description"]) for c in state["cookies"]]
        items += [("host", t["host"], t["description"]) for t in state["third_parties"]]
        for kind, key, desc in items:
            ok = desc == NO_DESCRIPTION or (
                isinstance(desc, dict) and all(desc.get(k) for k in ("run_by", "service", "says", "sources"))
            )
            if not ok:
                undescribed.append(f"{name}: {kind} {key}")
        # every host that received a request appears in the described list
        requested = {r["host"] for r in state["third_party_requests"]}
        assert requested == {t["host"] for t in state["third_parties"]}, name
    assert not undescribed, f"neither a reference entry nor '{NO_DESCRIPTION}': {undescribed}"


def test_notice_has_numbered_sentences(built):
    bundle = built[0]
    ids = [s["id"] for b in bundle["notice"]["blocks"] if b["type"] != "heading" for s in b["sentences"]]
    assert ids, "notice has no sentences"
    assert ids == [f"S{i}" for i in range(1, len(ids) + 1)], f"numbering has gaps or repeats: {ids}"
    assert any(b["type"] == "heading" for b in bundle["notice"]["blocks"]), "headings were lost"


def test_banner_has_a_control(built):
    banner = built[0]["banner"]
    assert banner["present"], "no banner found"
    assert banner["controls"], "banner has no controls"
    assert all(c["type"] and c["label"] for c in banner["controls"])


def test_page_loads_nothing_from_outside(built):
    html = (built[1] / "bundle.html").read_text(encoding="utf-8")
    outside = re.findall(r"""(?:src|href)\s*=\s*['"]?(?!data:)[a-z]+:|url\(\s*['"]?(?!data:)[a-z]+:|<link\b|@import""", html, re.I)
    assert not outside, f"page refers to outside resources: {outside}"


def test_invalid_capture_is_refused(captured):
    record = copy.deepcopy(captured("dev-01"))
    record["valid"] = False
    record["problems"] = ["before_choice: page requests with no stand-in: ['example.com']"]
    with pytest.raises(BundleError, match="invalid"):
        build_bundle(record, record["banner"].get("screenshot_png"), load_reference())


# Sites captured from folders outside data/synthetic (generated sites): the
# record notes the folders, and the out-of-date check uses them.

def test_capture_from_given_folders_bundles_and_goes_stale(tmp_path):
    """Slow (one capture). A generated copy of dev-01 bundles; after one site
    file changes, the same capture is refused."""
    from src.capture.capture import capture_site
    from src.generator.build import build
    from src.generator.spec import load
    site_dir, cp = build(load(Path(__file__).resolve().parents[1] / "data" / "synthetic" / "specs" / "dev-01.json"),
                         tmp_path / "gen")
    record = capture_site("dev-01", site_dir, cp)
    assert record["site_paths"] == {"site": str(site_dir), "clickpath": str(cp)}  # outside the repo: full paths
    png = record["banner"].get("screenshot_png")
    bundle = build_bundle(record, png, load_reference())
    assert "site_paths" not in json.dumps(bundle)  # where the site sat never reaches the bundle
    with open(site_dir / "style.css", "a", encoding="utf-8") as f:
        f.write("/* changed */\n")
    with pytest.raises(BundleError, match="out of date: site"):
        build_bundle(record, png, load_reference())


def test_record_of_a_synthetic_site_has_no_folder_note(captured):
    assert "site_paths" not in captured("dev-01")  # checked against data/synthetic as before


def test_generated_with_save_expected_is_refused():
    import subprocess, sys
    done = subprocess.run([sys.executable, "-m", "src.capture.capture", "--generated", "--save-expected", "dev-03"],
                          capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1], timeout=60)
    assert done.returncode != 0 and "--generated cannot be used with --save-expected" in done.stderr


def _strings(value):
    """Every string inside a loaded JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _our_wording(text: str) -> str:
    """Text with "quoted" parts removed: quotes are the companies' own words."""
    return re.sub(r'"[^"]*"', " ", text)


def test_no_verdict_words_in_reference_or_page_wording():
    """Our own wording in the reference list and the bundle states facts only.
    Not checked: company quotes in the reference list (their words, with
    attribution) and site text such as a banner label "Only necessary"
    (evidence, quoted as found)."""
    reference = json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))
    sources = {
        # Web addresses are the vendors' own naming, not our wording.
        "reference.json (outside quotes)": " ".join(
            _our_wording(s) for s in _strings(reference) if not s.startswith("http")
        ),
        "bundle.py state descriptions": " ".join(WINDOWS.values()) + " " + NO_DESCRIPTION,
        "page.py": (BUNDLE_SRC / "page.py").read_text(encoding="utf-8"),
    }
    found = [
        f"{name}: {word}"
        for name, text in sources.items()
        for word in VERDICT_WORDS
        if re.search(rf"\b{word}", text, re.I)
    ]
    assert not found, f"verdict words found: {found}"
