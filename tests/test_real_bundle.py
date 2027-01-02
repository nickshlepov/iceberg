"""The bundle of a real website (src/real/bundle.py): the same format as for the
synthetic sites, so that the arms and the baseline need no change.

Mostly on a record written by hand (test_real_complete.py); the last test takes
a whole capture of local pages through to the bundle. No arm calls a model here.
"""
import copy
import hashlib
import json

import pytest

from src.arms import arm_a, arm_b
from src.arms.findings import EVIDENCE_PATTERN
from src.baseline import run as baseline
from src.baseline.rules import find_all
from src.baseline.table import load_table
from src.bundle.bundle import WINDOWS, build_bundle as synthetic_bundle, load_reference as synthetic_reference
from src.real import bundle as bundle_module
from src.real.bundle import NO_BANNER_PICTURE, BundleError, build, build_bundle, load_reference, write_bundle
from src.real.capture import write_json
from src.real.complete import VISITS, judge
from tests.test_real_complete import (FOOTER, NO_BANNER, build_town, confirm, good_record, not_made, run, web)  # noqa: F401
from tests.test_real_visit import LATE, TRACKER, WIDGET

PNG = b"\x89PNG made up"
REFERENCE = synthetic_reference()


def record_with(change=None):
    record = good_record(hashlib.sha256(PNG).hexdigest())
    if change:
        change(record)
        record["verdict"] = judge(record)
    return record


def without_banner(record):
    record["sheet"]["banner"] = NO_BANNER
    record["banner"] = {"present": False}
    for visit in ("after_reject", "after_accept"):
        record["visits"][visit] = {"not_made": "no banner"}


def without_reject(record):
    not_made(record, "after_reject", "no way to reject was offered")
    record["sheet"]["banner"]["controls"] = record["banner"]["controls"] = record["banner"]["controls"][:1]


def without_notice(record):
    record["sheet"]["notice"] = {"present": False, "parts": [], "declined": []}
    record["visits"]["before_choice"]["record"]["notice"] = {"result": "no privacy page", "reasons": [], "blocks": []}


def written(tmp_path, record, png=PNG):
    bundle, picture = build_bundle(record, png, REFERENCE)
    write_bundle(bundle, picture, tmp_path / record["site"], [v for v in VISITS if "not_made" in record["visits"][v]])
    return bundle, (tmp_path / record["site"] / "bundle.html").read_text(encoding="utf-8")


# --- the format ---

def shape(value):
    """Names and types only. A list is described by all shapes found in it."""
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return sorted({json.dumps(shape(v), sort_keys=True) for v in value})
    return "number or none" if value is None or isinstance(value, float) else type(value).__name__


def same_shapes(real, synthetic, where="bundle"):
    """Every form in the real bundle must also occur in the synthetic one."""
    if isinstance(real, dict):
        assert list(real) == list(synthetic), where  # the same fields in the same order
        for k in real:
            same_shapes(real[k], synthetic[k], f"{where}.{k}")
    elif isinstance(real, list):
        assert set(shape(real)) <= set(shape(synthetic)), where
    else:
        assert type(real) is type(synthetic), where


def test_same_format_as_a_synthetic_bundle(captured):
    synthetic_record = captured("dev-01")
    synthetic = synthetic_bundle(synthetic_record, synthetic_record["banner"]["screenshot_png"], synthetic_reference())
    # dev-01 has cookies and hosts with a description; those without one are a plain sentence.
    for state in synthetic["states"].values():
        state["cookies"] += [{**c, "description": "No description available"} for c in state["cookies"][:1]]
        state["third_parties"] += [{**t, "description": "No description available"} for t in state["third_parties"][:1]]
    for change in (None, without_reject, without_notice):
        real, _ = build_bundle(record_with(change), PNG, REFERENCE)
        same_shapes(real, synthetic)
    # Without a banner: as the synthetic builder writes it, one field only.
    real, _ = build_bundle(record_with(without_banner), None, REFERENCE)
    assert real["banner"] == {"present": False}


def test_what_goes_into_the_bundle():
    record = record_with()
    bundle, png = build_bundle(record, PNG, REFERENCE)
    assert png == PNG and bundle["banner"]["controls"] == [{"type": "button", "label": n} for n in ("Accept", "Reject")]
    states = bundle["states"]
    assert {n: s["window"] for n, s in states.items()} == WINDOWS
    assert [t["host"] for t in states["before_choice"]["third_parties"]] == ["www.google-analytics.com"]
    assert states["before_choice"]["cookies"][0]["description"]["run_by"]
    # After a choice only what came after the click; the site itself is no third party.
    assert states["after_reject"]["third_party_requests"] == []
    assert states["after_accept"]["third_party_requests"] == [
        {"host": "www.google-analytics.com", "path": "/after_click", "resource_type": "fetch"}]
    assert bundle["notice"]["url"] == "https://x.ca/privacy" and bundle["notice"]["blocks"][1]["sentences"][1]["id"] == "S2"
    # Nothing that is not part of the format gets in.
    assert not any(word in json.dumps(bundle) for word in ('"part"', '"means"', '"partitioned"', '"phase"', "confirmed_at"))


def test_a_confirmed_second_domain_is_no_third_party():
    def change(record):
        record["visits"]["before_choice"]["record"]["requests"].append(
            {"host": "x-pools.ca", "path": "/", "resource_type": "document", "phase": "before_click", "source": "frame", "domain": "confirmed"})
    bundle, _ = build_bundle(record_with(change), PNG, REFERENCE)
    assert "x-pools.ca" not in json.dumps(bundle)


# --- visits that were not made ---

NOT_MADE_SENTENCE = ("Not made: this visit did not take place, so its lists are empty. "
                     "Empty lists here do not mean the visit recorded nothing.")


def without_accept(record):
    not_made(record, "after_accept", "no way to accept was offered")
    record["sheet"]["banner"]["controls"] = record["banner"]["controls"] = record["banner"]["controls"][1:]


@pytest.mark.parametrize("change, missing", [(without_banner, "RA"), (without_reject, "R"), (without_accept, "A")], ids=["no banner", "no reject", "no accept"])
def test_the_reason_stays_in_the_capture_file(tmp_path, change, missing):
    """The arms judge the banner; the bundle must not tell them why a visit is missing."""
    bundle, page = written(tmp_path, record_with(change))
    text = json.dumps(bundle)
    for hint in ("no banner", "no cookie banner", "no way to", "offered", "not possible", "impossible"):
        assert hint not in text
    windows = [bundle["states"][v]["window"] for v in VISITS]
    assert windows.count(NOT_MADE_SENTENCE) == len(missing) == page.count(NOT_MADE_SENTENCE)
    # Nothing on the page for a person claims a click that did not happen.
    for letter, name in (("R", "Reject"), ("A", "Accept")):
        gone = letter in missing
        assert (f"<h2>{name} visit</h2>\n<p class='window'>{NOT_MADE_SENTENCE}</p>" in page) == gone
        for claim in (f"one clicking {name}", f"After clicking {name}", f"After you clicked {name}"):
            assert (claim in page) != gone, claim
    assert ("This visit was made: one without a choice" in page) == (missing == "RA")
    assert page.count("held no cookies") == 0


def test_page_of_a_site_with_all_visits_is_unchanged(tmp_path):
    _, page = written(tmp_path, record_with())
    assert "These visits were made: one without a choice on the cookie banner, one clicking Reject, one clicking Accept." in page
    assert "Not made" not in page

def test_not_made_is_never_after_reject(tmp_path):
    for change, visits in ((without_banner, ["after_reject", "after_accept"]), (without_reject, ["after_reject"])):
        bundle, page = written(tmp_path, record_with(change))
        for name in VISITS:
            state = bundle["states"][name]
            if name in visits:
                assert state["window"] == NOT_MADE_SENTENCE and state["cookies"] == state["third_parties"] == state["third_party_requests"] == []
            else:
                assert state["window"] == WINDOWS[name] and state["cookies"]
        assert "After you clicked Reject" not in page  # not even "your browser held no cookies"
        assert ("After you clicked Accept" in page) == ("after_accept" not in visits)
        assert {f["issue_type"] for f in find_all(bundle, load_table())} == ({"R4"} if change is without_banner else {"R4", "R6"})


def test_picture_for_a_site_without_banner(tmp_path):
    bundle, page = written(tmp_path, record_with(without_banner), png=None)
    assert (tmp_path / "practice-01" / "banner.png").read_bytes() == NO_BANNER_PICTURE.read_bytes()
    assert "No cookie banner was visible on the first screen." in page
    # The same picture for every site: a changed one would change the evidence.
    assert hashlib.sha256(NO_BANNER_PICTURE.read_bytes()).hexdigest() == "f49a64c56f62e9032f8041a3c53777b7e273e21bc51c59db7b146bbf5c5cc5da"


def test_site_without_a_privacy_page(tmp_path):
    bundle, page = written(tmp_path, record_with(without_notice))
    assert bundle["notice"] == {"url": "No privacy page was found on this website.", "blocks": []}
    assert "No privacy page was found" in page and "The text of" not in page


# --- arms and baseline, unchanged ---

@pytest.mark.parametrize("change", [None, without_banner, without_reject, without_notice], ids=lambda c: c and c.__name__)
def test_arms_and_baseline_read_it_unchanged(tmp_path, monkeypatch, change):
    bundle, _ = written(tmp_path, record_with(change))
    monkeypatch.setattr(arm_a, "BUNDLES_DIR", tmp_path)
    monkeypatch.setattr(baseline, "BUNDLES_DIR", tmp_path)
    monkeypatch.setattr(baseline, "RUNS_DIR", tmp_path / "arms")
    text, png, _ = arm_a.load_bundle("practice-01")
    assert json.loads(text) == bundle and png.startswith(b"\x89PNG")
    assert [b["type"] for b in arm_a.user_content(text, png)] == ["image", "text"]
    assert [b["type"] for b in arm_b.user_content(text, png)] == ["input_image", "input_text"]
    log = json.loads(baseline.run_site("practice-01").read_text(encoding="utf-8"))
    assert log["outcome"] == "ok" and any(f["issue_type"] == "R4" for f in log["findings"])
    assert EVIDENCE_PATTERN  # the findings were checked against it in run_site


def test_arms_load_a_bundle_without_a_privacy_page(tmp_path, monkeypatch):
    """The same bundle as with a privacy page, except for the notice."""
    bundle, _ = written(tmp_path, record_with(without_notice))
    monkeypatch.setattr(arm_a, "BUNDLES_DIR", tmp_path)
    text, png, digest = arm_a.load_bundle("practice-01")
    loaded = json.loads(text)
    assert loaded["notice"] == {"url": "No privacy page was found on this website.", "blocks": []}
    assert {**loaded, "notice": None} == {**build_bundle(record_with(), PNG, REFERENCE)[0], "notice": None}
    for content in (arm_a.user_content(text, png), arm_b.user_content(text, png)):
        assert any("No privacy page was found on this website." in b.get("text", "") for b in content)
    assert digest == hashlib.sha256((tmp_path / "practice-01" / "bundle.json").read_bytes()).hexdigest()


# --- refusals ---

def test_no_bundle_from_an_incomplete_capture():
    for visit in VISITS:
        def unsettled(record):
            record["visits"][visit]["record"]["settling"] = [{"settled": False}]
        with pytest.raises(BundleError, match="incomplete"):
            build_bundle(record_with(unsettled), PNG, REFERENCE)
    edited = record_with(lambda r: r.update(finished=False))
    edited["verdict"]["whole"] = {"complete": True, "open": []}  # written in by hand
    with pytest.raises(BundleError, match="incomplete"):
        build_bundle(edited, PNG, REFERENCE)
    older = record_with()
    older["verdict"]["whole"]["complete"] = False  # the rules of that time said no
    with pytest.raises(BundleError, match="incomplete"):
        build_bundle(older, PNG, REFERENCE)


def test_picture_must_be_the_one_of_the_capture():
    for png in (None, PNG + b"x"):
        with pytest.raises(BundleError, match="picture"):
            build_bundle(record_with(), png, REFERENCE)


def test_hidden_label_that_the_format_cannot_express():
    cross = {"type": "button", "label": "×", "aria": "Reject all"}

    def change(answer):
        def apply(record):
            record["banner"]["controls"][1] = {**cross, "means": "question"}
            record["sheet"]["banner"].update(controls=[record["banner"]["controls"][0], cross], answers={"×": answer})
        return apply
    with pytest.raises(BundleError, match="cannot express"):
        build_bundle(record_with(change("reject")), PNG, REFERENCE)
    assert build_bundle(record_with(change("neither")), PNG, REFERENCE)


def test_no_bundle_without_the_list_for_real_websites(monkeypatch, tmp_path):
    monkeypatch.setattr(bundle_module, "REFERENCE_FILE", tmp_path / "missing.json")
    with pytest.raises(BundleError, match="reference list"):
        load_reference()


def test_only_the_last_capture_counts(tmp_path):
    def save(stamp, record):
        write_json(tmp_path / "captures" / f"{stamp}.json", {**record, "banner": {**record["banner"], "screenshot_file": f"{stamp}-banner.png"}})
        (tmp_path / "captures" / f"{stamp}-banner.png").write_bytes(PNG)
    with pytest.raises(BundleError, match="no capture"):
        build(tmp_path, REFERENCE, test=True)
    save("2027-01-01T100000Z", record_with())
    out, digest = build(tmp_path, REFERENCE, test=True)
    assert out.name == "2027-01-01T100000Z" and build(tmp_path, REFERENCE, test=True) == (out, digest)
    assert hashlib.sha256((out / "bundle.json").read_bytes()).hexdigest() == digest == (out / "bundle.sha256").read_text().split()[0]
    with pytest.raises(BundleError, match="trial capture"):  # made with test addresses: never a real one
        build(tmp_path, REFERENCE)
    save("2027-01-02T100000Z", record_with(lambda r: r.update(finished=False)))
    with pytest.raises(BundleError, match="incomplete"):  # no falling back to the day before
        build(tmp_path, REFERENCE, test=True)


# --- from the local website to the bundle ---

def test_from_a_local_website_to_the_bundle(web, tmp_path):  # noqa: F811
    build_town(web)
    confirm(web, tmp_path)
    run(tmp_path)
    out, _ = build(tmp_path, REFERENCE, test=True)
    bundle = json.loads((out / "bundle.json").read_text(encoding="utf-8"))
    found = {n: [t["host"] for t in s["third_parties"]] for n, s in bundle["states"].items()}
    assert found["before_choice"] == [TRACKER] and WIDGET in found["after_reject"] and LATE in found["after_accept"]
    assert LATE not in found["after_reject"]
    assert [c["name"] for c in bundle["states"]["after_reject"]["cookies"]] == ["choice"]
    assert bundle["notice"]["url"].endswith("/privacy") and len(bundle["notice"]["blocks"]) == 2
    assert (out / "banner.png").read_bytes().startswith(b"\x89PNG")
