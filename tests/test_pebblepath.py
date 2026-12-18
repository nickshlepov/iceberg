"""The Pebblepath Insights stand-in (an invented vendor, dev-14 build sheet).

One made-up site in a temporary folder, with Pebblepath only, running in every
state and kept running by the Reject click, captured once. Per page it asks
for one script and sends one beacon, on one host; it sets one first-party
cookie, _pp_uid, for 400 days, keeps it once set, and stores nothing else.
"""
import copy
import json

import pytest

from src.capture.capture import SYNTHETIC, capture_site
from src.generator.build import build
from src.generator.catalogue import CATALOGUE
from src.generator.spec import Spec

HOST = "track.pebblepath-insights.com"
FIRST = "127.0.0.1"  # the site's own domain in the capture
RAW = json.loads((SYNTHETIC / "specs" / "dev-01.json").read_text(encoding="utf-8"))
STUBS = json.loads((SYNTHETIC / "stubs" / "stubs.json").read_text(encoding="utf-8"))
STATES = ["before_choice", "after_accept", "after_reject"]


@pytest.fixture(scope="module")
def record(tmp_path_factory):
    raw = copy.deepcopy(RAW)
    raw["site_id"] = "pebblepath"
    raw["first_party_cookies"] = []
    raw["services"] = [{"service": "pebblepath_insights", "tracking_id": "pp-0000000",
                        "runs": {"no_choice": True, "after_accept": True, "after_reject": True}}]
    raw["embeds"] = []
    site, cp = build(Spec.model_validate(raw), tmp_path_factory.mktemp("gen") / "pebblepath")
    return capture_site("pebblepath", site, cp)


def state(record, name):
    return next(x for x in record["states"] if x["state"] == name)


def test_site_is_valid(record):
    assert record["valid"], record["problems"]


@pytest.mark.parametrize("name", STATES)
def test_one_script_and_one_beacon_per_state(record, name):
    # In the after-states these are the requests after the click: the page
    # opened after the click loads Pebblepath again.
    assert sorted((r["host"], r["path"]) for r in state(record, name)["requests"]) == [(HOST, "/hit"), (HOST, "/pp.js")]


@pytest.mark.parametrize("name", STATES)
def test_one_first_party_cookie_for_400_days(record, name):
    cookies = [c for c in state(record, name)["cookies"] if c["name"] != RAW["choice_cookie"]["name"]]
    assert [(c["name"], c["domain"]) for c in cookies] == [("_pp_uid", FIRST)]
    assert abs(cookies[0]["expires_in_days"] - 400) <= 1


def test_no_storage_code_and_no_cookie_free_option():
    entry = CATALOGUE["pebblepath_insights"]
    stub = (SYNTHETIC / "stubs" / STUBS[HOST]["file"]).read_text(encoding="utf-8")
    for text in (stub, entry.load_js, entry.stop_js):
        for word in ("localStorage", "sessionStorage", "indexedDB"):
            assert word.lower() not in text.lower(), word
    assert entry.load_js_none is None  # the vendor documents no way to run without its cookie


def test_stand_in_keeps_an_existing_cookie():
    # "After Reject: _pp_uid stays": the stand-in sets the cookie only when it
    # is missing, so the value set before the click is kept on later pages.
    stub = (SYNTHETIC / "stubs" / STUBS[HOST]["file"]).read_text(encoding="utf-8")
    assert "if (!/(?:^|; )_pp_uid=/.test(document.cookie))" in stub
