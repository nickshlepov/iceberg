"""The Tallyfox Analytics stand-in (an invented vendor, dev-11 build sheet).

One made-up site in a temporary folder, with Tallyfox only, running in every
state and kept running by the Reject click, captured once. Per page it asks
for one script and sends one collection request, on one host; it sets no
cookie and touches no storage.
"""
import copy
import json

import pytest

from src.capture.capture import SYNTHETIC, capture_site
from src.generator.build import build
from src.generator.catalogue import CATALOGUE
from src.generator.spec import Spec

HOST = "collect.tallyfox-analytics.com"
RAW = json.loads((SYNTHETIC / "specs" / "dev-01.json").read_text(encoding="utf-8"))
STUBS = json.loads((SYNTHETIC / "stubs" / "stubs.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def record(tmp_path_factory):
    raw = copy.deepcopy(RAW)
    raw["site_id"] = "tallyfox"
    raw["first_party_cookies"] = []
    raw["services"] = [{"service": "tallyfox_analytics", "tracking_id": "tf-0000000",
                        "runs": {"no_choice": True, "after_accept": True, "after_reject": True}}]
    raw["embeds"] = []
    site, cp = build(Spec.model_validate(raw), tmp_path_factory.mktemp("gen") / "tallyfox")
    return capture_site("tallyfox", site, cp)


def test_site_is_valid(record):
    assert record["valid"], record["problems"]


@pytest.mark.parametrize("state", ["before_choice", "after_accept", "after_reject"])
def test_one_script_and_one_collection_request_per_state(record, state):
    # In the after-states these are the requests after the click: the page
    # opened after the click loads Tallyfox again.
    s = next(x for x in record["states"] if x["state"] == state)
    assert sorted((r["host"], r["path"]) for r in s["requests"]) == [(HOST, "/collect"), (HOST, "/tf.js")]


@pytest.mark.parametrize("state", ["before_choice", "after_accept", "after_reject"])
def test_no_cookie_in_any_state(record, state):
    s = next(x for x in record["states"] if x["state"] == state)
    assert [c["name"] for c in s["cookies"] if c["name"] != RAW["choice_cookie"]["name"]] == []


def test_no_cookie_or_storage_code():
    entry = CATALOGUE["tallyfox_analytics"]
    stub = (SYNTHETIC / "stubs" / STUBS[HOST]["file"]).read_text(encoding="utf-8")
    for text in (stub, entry.load_js, entry.stop_js):
        for word in ("cookie", "localStorage", "sessionStorage", "indexedDB"):
            assert word.lower() not in text.lower(), word
    assert entry.load_js_none is None  # no cookie-free switch: there are no cookies to switch off
