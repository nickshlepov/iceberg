"""Arm A's run log, tested with a fake client: no API call is ever made.

Covers the two rules from 13 December: save the raw answer and usage before
parsing, and never let a missing optional detail (such as the request ID)
crash a run.
"""
import json
from types import SimpleNamespace

import pytest

from src.arms import arm_a

ANSWER = json.dumps({"findings": [{
    "issue_type": "R6", "location": "consent_banner", "evidence": ["banner"],
    "statement_kind": "observation", "confidence": 0.9, "explanation": "Example.",
}]})


class FakeMessage(SimpleNamespace):
    def model_dump(self, mode="json"):
        return {"content": [{"type": "text", "text": self.content[0].text}], "stop_reason": self.stop_reason}


def fake_message(text=ANSWER, stop_reason="end_turn"):
    return FakeMessage(
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        model=arm_a.MODEL,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=500,
                              cache_creation_input_tokens=0, cache_read_input_tokens=0),
    )


class FakeStream:
    """Like the SDK's stream, but with no request_id attribute at all."""
    def __init__(self, message):
        self.message = message
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        return False
    def get_final_message(self):
        return self.message


def fake_client(message):
    return SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: FakeStream(message)))


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(arm_a, "RUNS_DIR", tmp_path)
    monkeypatch.setattr(arm_a, "load_bundle", lambda site: ("{}", b"png", "0" * 64))
    return tmp_path


def test_missing_request_id_is_recorded_not_fatal(isolated):
    path = arm_a.run_site(fake_client(fake_message()), "dev-99")
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert rec["outcome"] == "ok"
    assert rec["request_id"] is None
    assert "request_id" in rec["missing"]
    assert rec["usage"]["input_tokens"] == 1000
    assert rec["cost"]["usd"] == pytest.approx(0.007)
    assert rec["raw_response"]["content"][0]["text"] == ANSWER


def test_answer_is_saved_even_if_parsing_crashes(isolated, monkeypatch):
    def broken(record, message):
        raise RuntimeError("parser bug")
    monkeypatch.setattr(arm_a, "_read_answer", broken)
    path = arm_a.run_site(fake_client(fake_message()), "dev-99")
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert rec["outcome"] == "harness_error"
    assert rec["usage"]["output_tokens"] == 500
    assert rec["raw_response"]["content"][0]["text"] == ANSWER


def test_schema_failure_keeps_the_raw_answer(isolated):
    path = arm_a.run_site(fake_client(fake_message(text='{"findings": [{"issue_type": "R9"}]}')), "dev-99")
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert rec["outcome"] == "schema_failure"
    assert rec["findings"] is None
    assert "R9" in rec["raw_response"]["content"][0]["text"]


# Sonnet 5.6 (26 Dec): two kinds of answer that Sonnet 5.5 did not give.

def test_answer_the_api_marks_as_not_matching_is_a_schema_failure(isolated):
    # The text parses, but the API says it does not match: it must not count as "ok".
    message = fake_message(text='{"findings": []}', stop_reason="schema_enforcement_failed")
    rec = json.loads(arm_a.run_site(fake_client(message), "dev-99").read_text(encoding="utf-8"))
    assert rec["outcome"] == "schema_failure"
    assert rec["findings"] is None
    assert "schema_enforcement_failed" in rec["error"]
    assert rec["cost"]["usd"] == pytest.approx(0.007)  # billed, so still counted


def test_only_the_last_text_block_is_read(isolated):
    message = fake_message()
    message.content.insert(0, SimpleNamespace(type="text", text='{"findings": [{"issue_type": "R'))
    rec = json.loads(arm_a.run_site(fake_client(message), "dev-99").read_text(encoding="utf-8"))
    assert rec["outcome"] == "ok"
    assert [f["issue_type"] for f in rec["findings"]] == ["R6"]
