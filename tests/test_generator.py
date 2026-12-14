"""The site generator: spec checks, no hints in its output, and the proof that
each dev spec rebuilds its hand-built site as the capture sees it."""
import copy
import json
import re
from html import escape

import pytest
from pydantic import ValidationError

from src.capture.capture import EXPECTED_DIR, SYNTHETIC, capture_site, facts_of
from src.capture.compare import differences
from src.generator.build import build, clickpath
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
