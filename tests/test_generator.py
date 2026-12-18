"""The site generator: spec checks, no hints in its output, and the proof that
each dev spec rebuilds its hand-built site as the capture sees it."""
import copy
import hashlib
import json
import re
from html import escape

import pytest
from pydantic import ValidationError

from src.capture.capture import EXPECTED_DIR, SYNTHETIC, capture_site, facts_of
from src.capture.compare import differences
from src.generator.build import _services_js, build, clickpath
from src.generator.check import evidence_differences
from src.generator.spec import Spec

SPECS = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((SYNTHETIC / "specs").glob("*.json"))}
RAW = SPECS["dev-01"]  # the single-screen banner
RAW2 = SPECS["dev-02"]  # the two-screen banner with a map

HINT_WORDS = [r"\bR[1-7]\b", r"\bissue", r"\bplanted", r"answer.?key", r"false signal", r"\bviolat"]
VERDICT_WORDS = ["essential", "necessary", "harmless", "problem", "violation", "compliant", "tracking"]


def changed(raw, edit):
    raw = copy.deepcopy(raw)
    edit(raw)
    return raw


@pytest.mark.parametrize("site", sorted(SPECS))
def test_dev_specs_are_valid(site):
    Spec.model_validate(SPECS[site])


@pytest.mark.parametrize("edit, where", [
    (lambda r: r.update(issue_type="R4"), "issue_type"),
    (lambda r: r["services"][0].update(label="x"), "label"),
    (lambda r: r["banner"]["first_screen"][0].update(planted=True), "planted"),
], ids=["top level", "service", "banner control"])
def test_unknown_fields_are_refused(edit, where):
    with pytest.raises(ValidationError, match=where):
        Spec.model_validate(changed(RAW, edit))


def test_only_invalid_tracking_ids():
    with pytest.raises(ValidationError, match="not one of the known invalid IDs"):
        Spec.model_validate(changed(RAW, lambda r: r["services"][0].update(tracking_id="G-ABC123")))


def test_unknown_service_is_refused():
    with pytest.raises(ValidationError, match="unknown service"):
        Spec.model_validate(changed(RAW, lambda r: r["services"][0].update(service="no_such_service")))


def test_sentences_must_split_back_the_same():
    # Two sentences given as one would shift every later S-number.
    edit = lambda r: r["notice"]["sections"][1]["blocks"][0]["p"].__setitem__(0, "One sentence. Another one.")
    with pytest.raises(ValidationError, match="split differently"):
        Spec.model_validate(changed(RAW, edit))


# Banner rules. Replaces the step-1 rule "accept and reject on the first
# screen": reject may now sit on a second screen, but a banner must still
# offer some way to accept and some way to reject.

def test_banner_without_any_reject_is_refused():
    edit = lambda r: r["banner"]["first_screen"].pop()  # dev-01 without Reject
    with pytest.raises(ValidationError, match="no way to reject"):
        Spec.model_validate(changed(RAW, edit))


def test_reject_only_on_second_screen_is_allowed():
    spec = Spec.model_validate(RAW2)
    assert clickpath(spec)["reject"] == ["#consent-1-2", "#consent-2-2"]  # Settings, then Reject all
    assert clickpath(spec)["accept"] == ["#consent-1-1"]


def test_save_with_nothing_ticked_counts_as_reject():
    edit = lambda r: r["banner"]["second_screen"]["controls"].pop()  # no Reject all, only Save
    spec = Spec.model_validate(changed(RAW2, edit))
    assert clickpath(spec)["reject"] == ["#consent-1-2", "#consent-2-1"]


def test_save_with_a_box_ticked_is_not_a_reject():
    def edit(r):
        r["banner"]["second_screen"]["controls"].pop()
        r["banner"]["second_screen"]["toggles"][1]["checked"] = True
    with pytest.raises(ValidationError, match="no way to reject"):
        Spec.model_validate(changed(RAW2, edit))


def test_open_settings_needs_a_second_screen():
    edit = lambda r: r["banner"].pop("second_screen")
    with pytest.raises(ValidationError, match="second screen"):
        Spec.model_validate(changed(RAW2, edit))


def test_every_embed_is_placed_once():
    edit = lambda r: r["home"]["sections"][2]["blocks"].pop()  # map listed but not placed
    with pytest.raises(ValidationError, match="placed once"):
        Spec.model_validate(changed(RAW2, edit))


def test_never_writes_into_data_synthetic():
    with pytest.raises(SystemExit):
        build(Spec.model_validate(RAW), SYNTHETIC / "sites" / "generated-test")
    assert not (SYNTHETIC / "sites" / "generated-test").exists()


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


@pytest.mark.parametrize("site", sorted(SPECS))
def test_generated_files_hold_no_hints(site, tmp_path):
    """Nothing the generator writes may hint at what a site does wrong. Site
    text from the spec may use ordinary words such as "necessary" (it is
    evidence), so the verdict words are checked on the generator's own
    wording only, with the spec's text taken out first."""
    raw = SPECS[site]
    site_dir, cp = build(Spec.model_validate(raw), tmp_path / site)
    files = [p for p in site_dir.rglob("*") if p.is_file()] + [cp]
    spec_text = sorted(set(_strings(raw)), key=len, reverse=True)
    for path in files:
        text = path.read_text(encoding="utf-8")
        hints = [w for w in HINT_WORDS if re.search(w, text, re.I)]
        assert not hints, f"{path.name}: {hints}"
        own = text
        for s in spec_text:
            own = own.replace(escape(s, quote=False), "").replace(s, "")
        verdicts = [w for w in VERDICT_WORDS if re.search(rf"\b{w}", own, re.I)]
        assert not verdicts, f"{path.name}: {verdicts}"


# ---------------------------------------------------------------- control styles
# Spec values prominent, muted and faint; the site gets plain size names only,
# so its own markup never describes a control as played down.

def test_new_styles_get_their_class(tmp_path):
    def edit(r):
        r["banner"]["first_screen"][0]["style"] = "prominent"
        r["banner"]["first_screen"][1].update(element="link", style="faint")
    site_dir, _ = build(Spec.model_validate(changed(RAW, edit)), tmp_path / "a")
    page = (site_dir / "index.html").read_text(encoding="utf-8")
    assert '<button type="button" id="consent-1-1" class="btn btn-lg">' in page
    assert '<a href="#" id="consent-1-2" class="link-sm">' in page  # still a real link, same id
    css = (site_dir / "style.css").read_text(encoding="utf-8")
    assert ".btn-lg {" in css and "a.link-sm {" in css and ".btn-sm {" not in css  # only the styles used

    edit2 = lambda r: r["banner"]["first_screen"][1].update(style="muted")  # Settings
    site_dir, _ = build(Spec.model_validate(changed(RAW2, edit2)), tmp_path / "b")
    assert '<button type="button" id="consent-1-2" class="btn btn-sm">' in (site_dir / "index.html").read_text(encoding="utf-8")
    css = (site_dir / "style.css").read_text(encoding="utf-8")
    assert ".btn-sm {" in css and ".btn-lg {" not in css and "a.link-sm {" not in css


@pytest.mark.parametrize("element, style", [
    ("button", "faint"), ("link", "muted"), ("link", "prominent"), ("link", "quiet"), ("text", "faint"),
])
def test_odd_style_combinations_are_refused(element, style):
    edit = lambda r: r["banner"]["first_screen"][1].update(element=element, style=style)
    with pytest.raises(ValidationError, match="style"):
        Spec.model_validate(changed(RAW, edit))


# ---------------------------------------------------------------- banner without a notice link
# A banner text may hold no {link} (dev-11 build sheet, Nick 18 Dec); then
# link_text is not needed and the banner has its buttons only.

def test_banner_without_notice_link(tmp_path):
    def edit(r):
        r["banner"]["text"] = "We use cookies. You can choose Accept or Reject."
        del r["banner"]["link_text"]
    site_dir, _ = build(Spec.model_validate(changed(RAW, edit)), tmp_path / "a")
    page = (site_dir / "index.html").read_text(encoding="utf-8")
    banner = page.split('<div id="banner-main">')[1].split("</div>")[0]
    assert "<p>We use cookies. You can choose Accept or Reject.</p>" in banner
    assert "<a " not in banner


@pytest.mark.parametrize("edit, message", [
    (lambda r: r["banner"].update(text="See {link} and {link}."), "at most one"),
    (lambda r: r["banner"].pop("link_text"), "link_text"),
], ids=["two links", "link without link_text"])
def test_banner_link_rules(edit, message):
    with pytest.raises(ValidationError, match=message):
        Spec.model_validate(changed(RAW, edit))


# Hashes of today's generator output, recorded before the styles and per-state
# cookies were added (16 December): old specs must build exactly as before.
OLD_FILES = {
    "dev-01": {"index.html": "737c1055ddbae13b23be571810c7f6e065adab39a733659bc780f542b2f66746",
               "privacy.html": "d513f48d64f0d1aacc45aaf18b29904ba151232fc226f5e60bb4393f2849575c",
               "js/site.js": "874f8ace597e0d88e4736e60e78088570e838059374826c5d4c1bff6bd3e2852",
               "js/services.js": "d680ee5c5d7a3c288c5c978d9e498603a04df94ab0af22134a5975fec6f3c108",
               "js/consent.js": "6add84a4649ace1c0c8609029b52da56a9b0c457d6f5bd9852e9f591b14c58da"},
    "dev-02": {"index.html": "01656d9fc3f7896b1d065505684f4d3b41649281d4add09b233957a25a78adec",
               "privacy.html": "b020a01269b2053d81c9f15815f034d90beef658e7c8a6afd440ee3a2862c0d1",
               "js/site.js": "2342979cc402e4ff9dd5ababa0602ba231c529dfc740bcbeb56cfd50c11e1de2",
               "js/services.js": "ae8a0467a4b56e7707fb2d35e7277f079417a2df52741babdcbd64de26285d7f",
               "js/consent.js": "f8d523f24c2c1d71a2ca21d192ee9ddc71c593456ba8f1c319e29eb2cdfc04bd"},
}
OLD_STYLE = "3472ce7f05eadd34a7845004d806bfb7bd5923dbcecf36f828af642d898e6cda"  # style.css, both sites
OLD_GA_NONE_SERVICES = "69d9e071a9cac757bc971315043473ae23fdf949a24a3c2ed3afcdbee3bffc2a"  # dev-01, GA "none"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("site", sorted(OLD_FILES))
def test_old_specs_build_as_before(site, tmp_path):
    site_dir, _ = build(Spec.model_validate(SPECS[site]), tmp_path / site)
    for rel, old in OLD_FILES[site].items():
        assert _sha((site_dir / rel).read_bytes()) == old, rel
    assert _sha((site_dir / "style.css").read_bytes()) == OLD_STYLE  # no new style used, no new rule


# ---------------------------------------------------------------- cookies per state

PER_STATE = {"no_choice": "none", "after_accept": "set", "after_reject": "none"}


def test_plain_none_builds_as_before():
    spec = Spec.model_validate(changed(RAW, lambda r: r["services"][0].update(cookies="none")))
    assert _sha(_services_js(spec).encode()) == OLD_GA_NONE_SERVICES


def test_per_state_cookies_code(tmp_path):
    spec = Spec.model_validate(changed(RAW, lambda r: r["services"][0].update(cookies=PER_STATE)))
    site_dir, _ = build(spec, tmp_path / "s")
    services = (site_dir / "js" / "services.js").read_text(encoding="utf-8")
    consent = (site_dir / "js" / "consent.js").read_text(encoding="utf-8")
    assert "function loadGoogleAnalytics(choice) {" in services
    assert "if ([null, 'rejected'].indexOf(choice) !== -1) {" in services  # the states that get "none"
    # The click passes the new choice in: the page read the stored one when it loaded.
    assert "loadGoogleAnalytics('accepted');" in consent
    assert "loadMetaPixel();" in consent  # plain vendors are called as before


def test_per_state_cookies_in_the_browser(tmp_path):
    """Slow (one capture). GA runs in every state, cookie-free except after
    Accept; it keeps running on Reject, so no cookie is deleted for it."""
    def edit(r):
        r["services"][0].update(cookies=PER_STATE, on_reject_click="keeps_running",
                                runs={"no_choice": True, "after_accept": True, "after_reject": True})
    site_dir, cp = build(Spec.model_validate(changed(RAW, edit)), tmp_path / "s")
    record = capture_site("dev-01", site_dir, cp)
    assert record["valid"], record["problems"]
    ga = {s["state"]: sorted(c["name"] for c in s["cookies"] if c["name"].startswith("_ga")) for s in record["states"]}
    assert ga["before_choice"] == [] and ga["after_reject"] == []
    assert "_ga" in ga["after_accept"]  # set on the page after the click


@pytest.mark.parametrize("cookies, match", [
    ({"no_choice": "none", "after_accept": "set"}, "after_reject"),  # a state missing
    ({**PER_STATE, "on_scroll": "none"}, "on_scroll"),  # an unknown state
    ({**PER_STATE, "after_accept": "some"}, "after_accept"),  # neither set nor none
    ("sometimes", "cookies"),
], ids=["missing state", "unknown state", "bad value", "bad plain value"])
def test_bad_cookies_are_refused(cookies, match):
    with pytest.raises(ValidationError, match=match):
        Spec.model_validate(changed(RAW, lambda r: r["services"][0].update(cookies=cookies)))


def test_per_state_none_needs_a_cookie_free_variant():
    edit = lambda r: r["services"][1].update(cookies=PER_STATE)  # meta_pixel has none
    with pytest.raises(ValidationError, match="no way to run without cookies"):
        Spec.model_validate(changed(RAW, edit))


@pytest.mark.parametrize("site", sorted(SPECS))
def test_generated_site_matches_handbuilt(site, tmp_path, captured):
    """Slow (one capture each, plus the shared hand-built one). The generated
    site gives the facts in its expected file and the same evidence as the
    hand-built site: notice blocks, banner text, cookies with lifetimes and
    requests per state."""
    site_dir, cp = build(Spec.model_validate(SPECS[site]), tmp_path / site)
    generated = capture_site(site, site_dir, cp)
    assert generated["valid"], generated["problems"]

    expected = json.loads((EXPECTED_DIR / f"{site}.json").read_text(encoding="utf-8"))
    diff = differences(expected, facts_of(generated))
    diff += evidence_differences(captured(site), generated)
    assert not diff, "\n  ".join(diff)
